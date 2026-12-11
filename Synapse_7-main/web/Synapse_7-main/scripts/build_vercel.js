"use strict";

const fs = require("fs");
const path = require("path");

const rawBase = (
  process.env.BACKEND_API_URL ||
  process.env.RENDER_BACKEND_URL ||
  process.env.SYNAPSE_API_BASE ||
  ""
)
  .trim()
  .replace(/\/+$/, "");

const targetPath = path.resolve(__dirname, "..", "..", "config.js");
fs.writeFileSync(
  targetPath,
  `// Generated during Vercel build\nwindow.SYNAPSE_API_BASE = ${JSON.stringify(rawBase)};\n`,
  "utf8"
);
console.log("Configured SYNAPSE_API_BASE ->", rawBase || "same-origin");
