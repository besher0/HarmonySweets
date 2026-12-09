import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Admin } from "./Admin";
import { MenuPage } from "./MenuPage";
import "./style.css";
import "./admin-cards.css";

function App() {
  const [admin, setAdmin] = useState(location.hash === "#admin");
  useEffect(() => {
    const fn = () => setAdmin(location.hash === "#admin");
    window.addEventListener("hashchange", fn);
    return () => window.removeEventListener("hashchange", fn);
  }, []);
  return admin ? <Admin /> : <MenuPage />;
}
createRoot(document.getElementById("root")!).render(<App />);
