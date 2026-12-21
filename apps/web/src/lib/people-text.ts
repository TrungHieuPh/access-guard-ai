import type { Employee } from "@/lib/types";

// Text rules of the message box: a person in the sentence is the token "Lê Minh Châu (E002)", which the API reads by ID.

export interface TextPart {
  text: string;
  isPerson: boolean;
}

/** An "@" being typed: where it starts and what follows it. */
export interface Mention {
  start: number;
  query: string;
}

export interface TextEdit {
  text: string;
  caret: number;
}

// After "@" up to the caret: a name or an ID. Punctuation, a line break or an email address ends it.
const MENTION_BEFORE_CARET = /(?:^|[\s,;:(])@([^@,;:()\n]{0,40})$/;
const EMPLOYEE_ID = /(?<![\p{L}\p{N}_.@-])\p{L}{1,4}\d{2,}(?![\p{L}\p{N}_@-])/gu;
const ID_LIST_SEPARATORS = /[\s,;]+/g;

export const toPersonToken = ({ full_name, id }: Pick<Employee, "full_name" | "id">) => `${full_name} (${id})`;

/** Cuts the text at the known people, so that they can be shown as chips. */
export function splitByPeople(text: string, tokens: string[]): TextPart[] {
  const parts: TextPart[] = [];
  let plainStart = 0;
  let index = 0;
  while (index < text.length) {
    const token = tokens.find((candidate) => text.startsWith(candidate, index));
    if (!token) {
      index += 1;
      continue;
    }
    if (index > plainStart) parts.push({ text: text.slice(plainStart, index), isPerson: false });
    parts.push({ text: token, isPerson: true });
    index += token.length;
    plainStart = index;
  }
  if (plainStart < text.length) parts.push({ text: text.slice(plainStart), isPerson: false });
  return parts;
}

export function findMention(text: string, caret: number): Mention | null {
  const query = MENTION_BEFORE_CARET.exec(text.slice(0, caret))?.[1];
  return query === undefined ? null : { start: caret - query.length - 1, query };
}

export function insertPerson(text: string, { start, query }: Mention, token: string): TextEdit {
  const rest = text.slice(start + query.length + 1);
  const space = /^[\s,.;:]/.test(rest) ? "" : " ";
  const typed = text.slice(0, start) + token + space;
  // Typing goes on behind the space, whether it was just added or already there.
  return { text: typed + rest, caret: typed.length + (/^\s/.test(rest) ? 1 : 0) };
}

/** Backspace right behind a person takes the whole person: half an ID could be somebody else. */
export function removePersonBefore(text: string, caret: number, tokens: string[]): TextEdit | null {
  const token = tokens.find((candidate) => text.slice(0, caret).endsWith(candidate));
  if (!token) return null;
  const start = caret - token.length;
  return { text: text.slice(0, start) + text.slice(caret), caret: start };
}

export function findEmployeeIds(text: string): string[] {
  return [...new Set([...text.matchAll(EMPLOYEE_ID)].map(([id]) => id.toUpperCase()))];
}

/** A column copied from a spreadsheet arrives with line breaks; as a list it reads like part of the sentence. */
export function joinPastedIds(text: string): string | null {
  const isOnlyIds = text.replace(EMPLOYEE_ID, "").replace(ID_LIST_SEPARATORS, "") === "";
  const ids = findEmployeeIds(text);
  return isOnlyIds && ids.length > 0 ? ids.join(", ") : null;
}

/** Replaces bare IDs by the person they belong to. IDs that already stand in a token, "(E002)", stay. */
export function nameEmployeeIds(text: string, employees: Employee[]): string {
  const tokenById = new Map(employees.map((employee) => [employee.id.toUpperCase(), toPersonToken(employee)]));
  return text.replace(EMPLOYEE_ID, (id: string, offset: number) =>
    text[offset - 1] === "(" ? id : (tokenById.get(id.toUpperCase()) ?? id),
  );
}
