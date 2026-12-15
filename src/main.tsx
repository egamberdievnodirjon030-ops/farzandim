import { render } from "preact";
import { App } from "./app";
import "./styles.css";
import { initNative } from "./lib/native";

// Android ilovasida shriftlar ilova ichidan olinadi (Google Fonts emas)
if (import.meta.env.MODE === "android") void import("./fonts.css");

const root = document.getElementById("app")!;
root.innerHTML = "";
render(<App />, root);
void initNative();
