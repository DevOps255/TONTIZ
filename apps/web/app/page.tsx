import { readFileSync } from "node:fs";
import path from "node:path";
import assets from "../content/assets.json";

// The template markup is injected untouched so the rendering stays identical.
// It is a trusted, build-time file: never pass user data through this path.
const html = readFileSync(path.join(process.cwd(), "content/landing.html"), "utf8");

export default function Landing() {
  return (
    <>
      <div dangerouslySetInnerHTML={{ __html: html }} />
      {/* defer keeps the jQuery plugins running in their original order */}
      {assets.js.map((src) => <script key={src} src={src} defer />)}
    </>
  );
}
