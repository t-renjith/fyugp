import fs from "node:fs";
import path from "node:path";
import { parse } from "csv-parse/sync";

const ROOT = process.cwd();

const SEMESTERS = [
  { id: "sem4", label: "Semester 4", subtitle: "VAC1, VAC2 & SEC", dir: "sem4/Published", coursesFile: "sem4/courses.csv" },
  { id: "sem2", label: "Semester 2", subtitle: "MDC, Minor 1 & Minor 2", dir: "sem 2/Published", coursesFile: "sem 2/Courses.csv" },
  { id: "sem6", label: "Semester 6", subtitle: "SEC", dir: "sem 6/Published", coursesFile: "sem 6/courses.csv", defaultType: "SEC" },
  { id: "sem1", label: "Semester 1", subtitle: "MDC, Minor 1 & Minor 2", dir: "sem 1/final allotment/Published", coursesFile: "sem 1/final allotment/allotment_summary.csv" },
];

function loadCourseCatalog(sem, publishedUrlByCode) {
  if (!sem.coursesFile) return [];
  const fullPath = path.join(ROOT, sem.coursesFile);
  if (!fs.existsSync(fullPath)) return [];

  const raw = fs.readFileSync(fullPath, "utf8");
  const records = parse(raw, { bom: true, columns: true, skip_empty_lines: true, relax_column_count: true, trim: true });
  const catalog = [];

  for (const r of records) {
    const code = (r["Course Code"] || r["Code"] || "").trim();
    if (!code) continue;
    catalog.push({
      code,
      title: (r["Course Name"] || r["Course"] || "").trim() || code,
      dept: (r["Dept"] || r["Department"] || "").trim(),
      type: (r["Course Type"] || r["Type"] || sem.defaultType || "").trim(),
      urlPath: publishedUrlByCode[code] || null,
    });
  }
  return catalog;
}

function slugify(str) {
  return str
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

function readCsvFolder(folderPath, sem, type, typeLabel) {
  if (!fs.existsSync(folderPath)) return [];
  const files = fs
    .readdirSync(folderPath)
    .filter((f) => f.toLowerCase().endsWith(".csv"))
    .sort((a, b) => a.localeCompare(b));

  return files.map((file) => {
    const raw = fs.readFileSync(path.join(folderPath, file), "utf8");
    const records = parse(raw, {
      bom: true,
      skip_empty_lines: true,
      relax_column_count: true,
    });
    const name = file.replace(/\.csv$/i, "");
    const slug = slugify(name);
    const headers = records[0] || [];
    const rows = records.slice(1);
    const urlPath = `${sem.id}/${type}/${slug}/`;
    return {
      name,
      file,
      slug,
      urlPath,
      permalink: `${urlPath}index.html`,
      semId: sem.id,
      semLabel: sem.label,
      semSubtitle: sem.subtitle,
      typeLabel,
      count: rows.length,
      headers,
      rows,
    };
  });
}

export default function () {
  const semesters = [];
  const pages = [];

  for (const sem of SEMESTERS) {
    const base = path.join(ROOT, sem.dir);
    let departments = readCsvFolder(path.join(base, "Department Wise"), sem, "dept", "Department Wise");
    let courses = readCsvFolder(path.join(base, "Course Wise"), sem, "course", "Course Wise");

    if (sem.excludeVacAllotment) {
      courses = courses.filter((c) => !/^KU\d+VAC/i.test(c.name));
      departments = departments.map((d) => {
        const keepIdx = d.headers
          .map((h, i) => (/^VAC\d*/i.test(h.trim()) ? -1 : i))
          .filter((i) => i >= 0);
        return {
          ...d,
          headers: keepIdx.map((i) => d.headers[i]),
          rows: d.rows.map((r) => keepIdx.map((i) => r[i] ?? "")),
        };
      });
    }

    if (departments.length === 0 && courses.length === 0) continue;

    const publishedUrlByCode = {};
    for (const c of courses) {
      const code = c.name.split(" - ")[0].trim();
      if (code) publishedUrlByCode[code] = c.urlPath;
    }

    const courseCatalog = loadCourseCatalog(sem, publishedUrlByCode);
    const catalogByCode = Object.fromEntries(courseCatalog.map((c) => [c.code, c]));

    semesters.push({
      id: sem.id,
      label: sem.label,
      subtitle: sem.subtitle,
      departments: departments.map(({ name, urlPath, count }) => ({ name, urlPath, count })),
      courses: courses.map(({ name, urlPath, count }) => {
        const parts = name.split(" - ");
        const code = parts[0].trim();
        const fallbackTitle = parts.slice(1).join(" - ").trim();
        const meta = catalogByCode[code] || {};
        return {
          name,
          code,
          title: meta.title || fallbackTitle || code,
          dept: meta.dept || "",
          type: meta.type || sem.defaultType || "",
          urlPath,
          count,
        };
      }),
      courseCatalog,
    });

    pages.push(...departments, ...courses);
  }

  return { semesters, pages };
}
