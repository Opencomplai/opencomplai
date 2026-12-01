/**
 * Typed wrappers around the three JSON catalogs copied at build time from
 * packages/core/src/opencomplai_core/compliance_checker/data/.
 * Catalogs are inlined by esbuild — zero runtime fetches.
 */
import obligationsRaw from "./data/obligations.json";
import statusChangesRaw from "./data/status_changes.json";
import helpContentRaw from "./data/help_content.json";

export interface ObligationItem {
  id: string;
  title: string;
  body: string;
  article_ref: string;
}

export interface StatusChangeItem {
  id: string;
  title: string;
  body: string;
}

export interface HelpSection {
  title: string;
  body: string;
}

export interface EntityRole {
  title: string;
  description: string;
}

// Build typed maps from the raw JSON (keys become the id field)
const OBLIGATIONS: Record<string, Omit<ObligationItem, "id">> =
  obligationsRaw as Record<string, Omit<ObligationItem, "id">>;

const STATUS_CHANGES: Record<string, Omit<StatusChangeItem, "id">> =
  statusChangesRaw as Record<string, Omit<StatusChangeItem, "id">>;

// help_content.json holds title/body sections plus the entity_roles map, which has a
// different shape, so the sections are picked out by shape instead of cast.
const isSection = (value: unknown): value is HelpSection =>
  typeof value === "object" && value !== null && "title" in value && "body" in value;

export const HELP_CONTENT: Record<string, HelpSection> = Object.fromEntries(
  Object.entries(helpContentRaw).filter((entry): entry is [string, HelpSection] => isSection(entry[1]))
);

// Per-operator-role definitions, shared with the CLI wizard via help_content.json.
// Defensive default: older copies of the catalog may not carry the entity_roles key.
export const ENTITY_ROLES: Record<string, EntityRole> = helpContentRaw.entity_roles ?? {};

export function getObligation(id: string): ObligationItem {
  const entry = OBLIGATIONS[id];
  if (!entry) throw new Error(`Unknown obligation id: ${id}`);
  return { id, ...entry };
}

export function getStatusChange(id: string): StatusChangeItem {
  const entry = STATUS_CHANGES[id];
  if (!entry) throw new Error(`Unknown status_change id: ${id}`);
  return { id, ...entry };
}
