/**
 * Deep links: website URLs (https://<domain>/bn/lessons/12, /en/courses/foundations, /bn/saudi, …) and the
 * app scheme (arabicacademy://lesson/12) open the matching screen.
 */
export function mapIncomingPath(path: string): string {
  let p = path;
  try {
    if (/^[a-z]+:\/\//i.test(p)) p = new URL(p).pathname;
  } catch {
    return "/";
  }
  p = p.replace(/^\/(bn|en|ar)(?=\/|$)/, "") || "/";
  const lesson = /^\/lessons?\/(\d+)(?:\/practice)?\/?$/.exec(p);
  if (lesson) return p.includes("practice") ? `/practice/${lesson[1]}` : `/lesson/${lesson[1]}`;
  const course = /^\/courses?\/([\w-]+)\/?$/.exec(p);
  if (course) return `/course/${course[1]}`;
  if (/^\/saudi\/?$/.test(p)) return "/saudi";
  if (/^\/revision\/?$/.test(p)) return "/revision";
  if (/^\/ai-teacher\/?$/.test(p)) return "/ai";
  return "/";
}

export function redirectSystemPath({ path }: { path: string; initial: boolean }) {
  return mapIncomingPath(path);
}
