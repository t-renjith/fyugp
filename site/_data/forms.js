import fs from "node:fs";
import path from "node:path";

const FORMS_MD = path.join(process.cwd(), "site", "_data", "forms.md");

export default function () {
  if (!fs.existsSync(FORMS_MD)) return [];

  const raw = fs.readFileSync(FORMS_MD, "utf8").replace(/<!--[\s\S]*?-->/g, "");
  const lines = raw.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);

  const forms = [];
  let pendingTitle = "";

  for (const line of lines) {
    const mdMatch = line.match(/^(?:[-*]\s*)?\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/i);
    if (mdMatch) {
      forms.push({ title: mdMatch[1].trim(), url: mdMatch[2].trim() });
      pendingTitle = "";
      continue;
    }

    if (/^https?:\/\/\S+$/i.test(line)) {
      forms.push({
        title: pendingTitle || "Preference Form",
        url: line,
      });
      pendingTitle = "";
      continue;
    }

    pendingTitle = line.replace(/^(?:#+\s*|[-*]\s*)/, "").trim();
  }

  return forms;
}
