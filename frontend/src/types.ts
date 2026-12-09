export type Category = {
  id: number;
  name: string;
  position: number;
  active: boolean;
};
export type Variant = { name: string; price_cents: number };
export type Product = {
  id: number;
  category_id: number;
  name: string;
  description: string;
  image: string;
  position: number;
  active: boolean;
  variants: Variant[];
};
export type Menu = {
  categories: Category[];
  products: Product[];
  currency: string;
  phone: string;
};
export type Line = { product_id: number; variant: string; quantity: number };
export type Quote = {
  id: string;
  pdf_path: string;
  total_cents: number;
  currency: string;
  phone: string;
  rows: {
    name: string;
    variant: string;
    quantity: number;
    total_cents: number;
  }[];
};
