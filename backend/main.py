import os, json, sqlite3, secrets, time, hmac, io, re
from pathlib import Path
from contextlib import asynccontextmanager, contextmanager
from decimal import Decimal
from xml.sax.saxutils import escape
from fastapi import FastAPI, HTTPException, Request, Depends, Response, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as PDFImage

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("DATA_DIR", str(ROOT / "backend" / "data")))
ASSETS = ROOT / "assets"
UPLOADS = DATA / "uploads"
PDFS = DATA / "pdfs"
for folder in (DATA, ASSETS, UPLOADS, PDFS):
    folder.mkdir(parents=True, exist_ok=True)
PHONE = os.getenv("WHATSAPP_NUMBER", "14374192018")
CURRENCY = os.getenv("CURRENCY", "CAD")
SECURE = os.getenv("COOKIE_SECURE", "1") == "1"
PASSWORD = os.getenv("ADMIN_PASSWORD", "")
sessions = {}
attempts = {}
Image.MAX_IMAGE_PIXELS = 20_000_000

@contextmanager
def db():
    con = sqlite3.connect(DATA / "menu.sqlite3", timeout=15)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()

def initialize():
    with db() as con:
        con.execute("CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        if not con.execute("SELECT 1 FROM metadata WHERE key='seeded'").fetchone():
            seed = json.loads((ROOT / "backend" / "seed.json").read_text())
            for table in ("categories", "products"):
                for item in seed[table]:
                    con.execute(f"INSERT INTO {table}(id,data) VALUES(?,?)", (item["id"],json.dumps(item)))
            con.execute("INSERT INTO metadata VALUES('seeded','1')")

@asynccontextmanager
async def lifespan(app):
    initialize()
    yield

app = FastAPI(title="Harmony Sweets API", lifespan=lifespan)

class Category(BaseModel):
    name: str = Field(min_length=1,max_length=100)
    position: int = Field(default=0,ge=0,le=10000)
    active: bool = True

class Variant(BaseModel):
    name: str = Field(min_length=1,max_length=80)
    price_cents: int = Field(ge=0,le=10000000)

class Product(BaseModel):
    category_id: int
    name: str = Field(min_length=1,max_length=120)
    description: str = Field(default="",max_length=2000)
    image: str = Field(default="",max_length=250)
    position: int = Field(default=0,ge=0,le=10000)
    active: bool = True
    variants: list[Variant] = Field(min_length=1,max_length=20)

class Login(BaseModel):
    password: str = Field(max_length=512)

class Line(BaseModel):
    product_id: int
    variant: str = Field(min_length=1,max_length=80)
    quantity: int = Field(ge=1,le=999)

class Basket(BaseModel):
    items: list[Line] = Field(min_length=1,max_length=100)

def all_rows(con, table):
    return sorted([dict(json.loads(r["data"]),id=r["id"]) for r in con.execute(f"SELECT * FROM {table}")], key=lambda r:(r["position"],r["id"]))

def read_row(con,table,id):
    r=con.execute(f"SELECT data FROM {table} WHERE id=?",(id,)).fetchone()
    if not r:
        raise HTTPException(404,"Not found")
    return dict(json.loads(r["data"]),id=id)

def admin(request: Request):
    if request.headers.get("x-harmony-admin") != "1":
        raise HTTPException(403,"Missing admin header")
    token=request.cookies.get("harmony_session","")
    if sessions.get(token,0)<time.time():
        raise HTTPException(401,"Sign in required")

@app.post("/api/admin/login")
def login(body: Login, request: Request, response: Response):
    if request.headers.get("x-harmony-admin") != "1":
        raise HTTPException(403,"Missing admin header")
    if not PASSWORD or len(PASSWORD)<12:
        raise HTTPException(503,"Configure ADMIN_PASSWORD (12+ characters)")
    now=time.time()
    key=request.client.host if request.client else "unknown"
    recent=[t for t in attempts.get(key,[]) if t>now-300]
    if len(recent)>=8:
        raise HTTPException(429,"Try again later")
    if not hmac.compare_digest(body.password.encode(),PASSWORD.encode()):
        attempts[key]=recent+[now]
        raise HTTPException(401,"Incorrect password")
    attempts.pop(key,None)
    for token in list(sessions):
        if sessions[token]<now: sessions.pop(token,None)
    token=secrets.token_urlsafe(32)
    sessions[token]=now+28800
    response.set_cookie("harmony_session",token,httponly=True,secure=SECURE,samesite="strict",max_age=28800,path="/api")
    return {"ok":True}

@app.post("/api/admin/logout",dependencies=[Depends(admin)])
def logout(request: Request,response: Response):
    sessions.pop(request.cookies.get("harmony_session",""),None)
    response.delete_cookie("harmony_session",path="/api",secure=SECURE,httponly=True,samesite="strict")
    return {"ok":True}

@app.get("/api/menu")
def menu():
    with db() as con:
        cats=[c for c in all_rows(con,"categories") if c["active"]]
        ids={c["id"] for c in cats}
        products=[p for p in all_rows(con,"products") if p["active"] and p["category_id"] in ids]
    return {"categories":cats,"products":products,"currency":CURRENCY,"phone":PHONE}

@app.get("/api/admin/menu",dependencies=[Depends(admin)])
def admin_menu():
    with db() as con:
        return {"categories":all_rows(con,"categories"),"products":all_rows(con,"products"),"currency":CURRENCY,"phone":PHONE}

def save(table, body, id=None):
    data=body.model_dump()
    with db() as con:
        if table=="products":
            read_row(con,"categories",data["category_id"])
            names=[v["name"].strip().casefold() for v in data["variants"]]
            if any(not n for n in names) or len(names)!=len(set(names)):
                raise HTTPException(422,"Variant names must be distinct")
            if data["image"] and not re.fullmatch(r"/(?:assets|uploads)/[a-zA-Z0-9_-]+\.webp",data["image"]):
                raise HTTPException(422,"Invalid image path")
        if id is None:
            id=con.execute(f"INSERT INTO {table}(data) VALUES(?)",(json.dumps(data),)).lastrowid
        else:
            read_row(con,table,id)
            con.execute(f"UPDATE {table} SET data=? WHERE id=?",(json.dumps(data),id))
    return dict(data,id=id)

@app.post("/api/admin/categories",dependencies=[Depends(admin)])
def add_category(body: Category): return save("categories",body)

@app.put("/api/admin/categories/{id}",dependencies=[Depends(admin)])
def edit_category(id:int,body:Category): return save("categories",body,id)

@app.delete("/api/admin/categories/{id}",dependencies=[Depends(admin)])
def delete_category(id:int):
    with db() as con:
        read_row(con,"categories",id)
        if any(p["category_id"]==id for p in all_rows(con,"products")):
            raise HTTPException(409,"Move or delete products before deleting category")
        con.execute("DELETE FROM categories WHERE id=?",(id,))
    return {"ok":True}

@app.post("/api/admin/products",dependencies=[Depends(admin)])
def add_product(body:Product): return save("products",body)

@app.put("/api/admin/products/{id}",dependencies=[Depends(admin)])
def edit_product(id:int,body:Product): return save("products",body,id)

@app.delete("/api/admin/products/{id}",dependencies=[Depends(admin)])
def delete_product(id:int):
    with db() as con:
        read_row(con,"products",id)
        con.execute("DELETE FROM products WHERE id=?",(id,))
    return {"ok":True}

@app.post("/api/admin/upload",dependencies=[Depends(admin)])
async def upload(file:UploadFile=File(...)):
    raw=await file.read(8*1024*1024+1)
    if len(raw)>8*1024*1024: raise HTTPException(413,"Image exceeds 8 MB")
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im=ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1200,1200))
            name=secrets.token_hex(16)+".webp"
            im.save(UPLOADS/name,"WEBP",quality=88)
    except Exception:
        raise HTTPException(422,"Invalid image")
    return {"image":"/uploads/"+name}

def quote(basket):
    with db() as con:
        rows=[]
        for line in basket.items:
            p=read_row(con,"products",line.product_id)
            c=read_row(con,"categories",p["category_id"])
            v=next((v for v in p["variants"] if v["name"]==line.variant),None)
            if not p["active"] or not c["active"] or not v:
                raise HTTPException(409,"A product or size is no longer available. Refresh the menu.")
            rows.append({"name":p["name"],"variant":v["name"],"quantity":line.quantity,"price_cents":v["price_cents"],"total_cents":v["price_cents"]*line.quantity})
    return rows,sum(r["total_cents"] for r in rows)

def money(cents):
    return f"{CURRENCY} {Decimal(cents)/100:.2f}"

def generate_pdf(path,rows,total,ref):
    styles=getSampleStyleSheet()
    styles["Title"].fontName="Times-Roman"
    styles["Title"].textColor=colors.HexColor("#493e34")
    doc=SimpleDocTemplate(str(path),leftMargin=20*mm,rightMargin=20*mm,topMargin=16*mm,bottomMargin=18*mm)
    logo=ASSETS/"logo.webp"
    story=[]
    if logo.exists():
        story.append(PDFImage(str(logo),width=34*mm,height=36*mm))
    story += [Paragraph("Harmony Sweets",styles["Title"]),Paragraph("Order request &nbsp; | &nbsp; "+ref,styles["Normal"]),Spacer(1,8*mm)]
    data=[["Item / size","Qty","Unit price","Amount"]]
    for r in rows:
        data.append([Paragraph(escape(r["name"])+"<br/>"+escape(r["variant"]),styles["Normal"]),str(r["quantity"]),money(r["price_cents"]),money(r["total_cents"])])
    data.append(["Estimated total","", "",money(total)])
    table=Table(data,colWidths=[75*mm,13*mm,38*mm,38*mm],repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#c3a36f")),("BACKGROUND",(0,1),(-1,-1),colors.HexColor("#f8f3eb")),("TEXTCOLOR",(0,0),(-1,-1),colors.HexColor("#493e34")),("VALIGN",(0,0),(-1,-1),"TOP"),("ALIGN",(1,0),(-1,-1),"RIGHT"),("BOTTOMPADDING",(0,0),(-1,-1),9),("LINEABOVE",(0,-1),(-1,-1),1,colors.HexColor("#c3a36f"))]))
    story += [table,Spacer(1,6*mm),Paragraph("Order request only. Availability, tax and delivery are confirmed by the owner.",styles["Normal"])]
    def frame(canvas,doc):
        w,h=doc.pagesize
        canvas.setStrokeColor(colors.HexColor("#c3a36f"));canvas.rect(10*mm,10*mm,w-20*mm,h-20*mm)
        canvas.setFont("Times-Roman",10);canvas.drawCentredString(w/2,12*mm,"Harmony Sweets  |  "+str(doc.page))
    doc.build(story,onFirstPage=frame,onLaterPages=frame)

@app.post("/api/orders/pdf")
def order_pdf(basket:Basket,request:Request):
    rows,total=quote(basket)
    now=time.time()
    for p in PDFS.glob("*.pdf"):
        if p.stat().st_mtime<now-86400: p.unlink(missing_ok=True)
    if len(list(PDFS.glob("*.pdf")))>=2000:
        raise HTTPException(503,"PDF capacity reached; try later")
    token=secrets.token_urlsafe(24)
    generate_pdf(PDFS/(token+".pdf"),rows,total,token[:8].upper())
    return {"id":token,"pdf_path":"/api/orders/pdf/"+token,"total_cents":total,"currency":CURRENCY,"phone":PHONE,"rows":rows}

@app.get("/api/orders/pdf/{token}")
def get_pdf(token:str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{32}",token): raise HTTPException(404)
    path=PDFS/(token+".pdf")
    if not path.exists() or path.stat().st_mtime<time.time()-86400: raise HTTPException(404,"PDF expired")
    return FileResponse(path,media_type="application/pdf",filename="HarmonySweets-order.pdf",headers={"Cache-Control":"private, no-store","X-Robots-Tag":"noindex"})

app.mount("/assets",StaticFiles(directory=ASSETS),name="assets")
app.mount("/uploads",StaticFiles(directory=UPLOADS),name="uploads")
if (ROOT/"frontend"/"dist").exists():
    app.mount("/",StaticFiles(directory=ROOT/"frontend"/"dist",html=True),name="frontend")
