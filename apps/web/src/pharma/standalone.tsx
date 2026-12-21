import { createRoot } from "react-dom/client";
import "./standalone.css";
import Pharma from "./Pharma";
createRoot(document.getElementById("main")!).render(<Pharma standalone />);
