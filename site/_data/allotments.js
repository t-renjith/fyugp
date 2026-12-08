import fs from "node:fs";
import path from "node:path";
import { parse } from "csv-parse/sync";

const ROOT = process.cwd();

const SEMESTERS = [
  { id: "sem4", label: "Semester 4", subtitle: "VAC1, VAC2 & SEC", dir: "sem4/Published" },
  { id: "sem2", label: "Semester 2", subtitle: "MDC", dir: "sem 2/Published" },
  { id: "sem6", label: "Semester 6", subtitle: "SEC", dir: "sem 6/Published" },
];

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
    const departments = readCsvFolder(path.join(base, "Department Wise"), sem, "dept", "Department Wise");
    const courses = readCsvFolder(path.join(base, "Course Wise"), sem, "course", "Course Wise");
    if (departments.length === 0 && courses.length === 0) continue;

    semesters.push({
      id: sem.id,
      label: sem.label,
      subtitle: sem.subtitle,
      departments: departments.map(({ name, urlPath, count }) => ({ name, urlPath, count })),
      courses: courses.map(({ name, urlPath, count }) => ({ name, urlPath, count })),
    });

    pages.push(...departments, ...courses);
  }

  return { semesters, pages };
}
