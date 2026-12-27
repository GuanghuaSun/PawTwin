// A public reading position. Never put room keys, nicknames, dates or financial data here.
export function bookmark(name, owner, chapter) {
  if (typeof name !== "string" || !/^[A-Za-z]{2,16}$/.test(name) ||
      typeof owner !== "boolean" || !Number.isInteger(chapter) || chapter < 1 || chapter > 12) return "";
  return [name.toUpperCase(), owner ? "PET" : "ME", String(chapter).padStart(2, "0")].join("-");
}

export function resolveBookmark(catalog, raw) {
  if (!catalog || typeof raw !== "string" || raw.length > 48) return null;
  const match = /^([a-z]{2,16})-(PET|ME)-(0[1-9]|1[0-2])$/i.exec(raw.trim());
  if (!match) return null;
  const name = match[1].toUpperCase();
  const matches = Object.values(catalog).filter(row => row.name.toUpperCase() === name);
  if (matches.length !== 1) return null;
  return {id: matches[0].id, owner: match[2].toUpperCase() === "PET", chapter: Number(match[3])};
}
