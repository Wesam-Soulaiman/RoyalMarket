export function slugifyCatalogName(value: string): string {
  return value
    .normalize('NFKD')
    .toLocaleLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}
