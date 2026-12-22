import { render } from "preact";
import { App } from "./app";
import "./fonts.css";
import "./styles.css";
import { initNative } from "./lib/native";
import { initCare } from "./lib/care";

// Har sahifa boshidan ochiladi (brauzer eski joyga sakratmasin)
if ("scrollRestoration" in history) history.scrollRestoration = "manual";

const root = document.getElementById("app")!;
root.innerHTML = "";
render(<App />, root);
void initNative().then(initCare);
