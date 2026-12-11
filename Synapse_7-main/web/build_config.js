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

fs.writeFileSync(
  path.join(__dirname, "config.js"),
  `window.SYNAPSE_API_BASE = ${JSON.stringify(rawBase)};\n`,
  "utf8"
);
console.log("SYNAPSE_API_BASE:", rawBase || "same-origin");
