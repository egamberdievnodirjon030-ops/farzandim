import { render } from "preact";
import { App } from "./app";
import "./fonts.css";
import "./styles.css";
import { initNative } from "./lib/native";

const root = document.getElementById("app")!;
root.innerHTML = "";
render(<App />, root);
void initNative();
