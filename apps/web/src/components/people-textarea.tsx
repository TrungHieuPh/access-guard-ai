"use client";

import { useRef, useState, type ClipboardEvent, type KeyboardEvent } from "react";
import { flushSync } from "react-dom";

import { EmployeeOptions, useEmployeeOptions } from "@/components/employee-options";
import { Popover, PopoverAnchor, PopoverContent } from "@/components/ui/popover";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import {
  findEmployeeIds,
  findMention,
  insertPerson,
  joinPastedIds,
  nameEmployeeIds,
  removePersonBefore,
  splitByPeople,
  toPersonToken,
  type TextEdit,
} from "@/lib/people-text";
import type { Employee } from "@/lib/types";

const VISIBLE_ROWS = 3;
/** Lookups of one paste. IDs beyond it stay as typed; the API reads those as well. */
const MAX_PASTED_IDS = 20;
/** An ID can also be the beginning of longer ones ("E01" of "E010"), so a few matches are needed to find the exact one. */
const MATCHES_PER_ID = 20;

async function findEmployeeById(id: string): Promise<Employee | undefined> {
  const { items } = await api.listEmployees({ search: id, limit: MATCHES_PER_ID, offset: 0 });
  return items.find((employee) => employee.id.toUpperCase() === id);
}

async function findEmployeesByIds(ids: string[]): Promise<Employee[]> {
  const lookups = await Promise.allSettled(ids.slice(0, MAX_PASTED_IDS).map(findEmployeeById));
  return lookups.flatMap((lookup) => (lookup.status === "fulfilled" && lookup.value ? [lookup.value] : []));
}

interface PeopleTextareaProps {
  id: string;
  value: string;
  placeholder: string;
  isInvalid: boolean;
  onChange: (text: string) => void;
  onBlur: () => void;
}

function usePeopleText({ value, onChange }: Pick<PeopleTextareaProps, "value" | "onChange">) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const [tokens, setTokens] = useState<string[]>([]);
  const [caret, setCaret] = useState(0);

  const addPeople = (people: Employee[]) => setTokens((known) => [...new Set([...known, ...people.map(toPersonToken)])]);
  const applyEdit = (edit: TextEdit) => {
    // The caret can only be placed once the new text is in the textarea.
    flushSync(() => {
      onChange(edit.text);
      setCaret(edit.caret);
    });
    textareaRef.current?.setSelectionRange(edit.caret, edit.caret);
  };

  /** Pasted IDs show up as they are at once, and become names as soon as the API has found them. */
  const handlePaste = async (event: ClipboardEvent<HTMLTextAreaElement>) => {
    const pasted = event.clipboardData.getData("text");
    const ids = findEmployeeIds(pasted);
    if (ids.length === 0) return;
    const list = joinPastedIds(pasted);
    if (list) {
      event.preventDefault();
      const { selectionStart, selectionEnd } = event.currentTarget;
      applyEdit({ text: value.slice(0, selectionStart) + list + value.slice(selectionEnd), caret: selectionStart + list.length });
    }
    const people = await findEmployeesByIds(ids);
    const textarea = textareaRef.current;
    if (!textarea || people.length === 0) return;
    addPeople(people);
    const typedBefore = textarea.value.slice(0, textarea.selectionStart);
    applyEdit({ text: nameEmployeeIds(textarea.value, people), caret: nameEmployeeIds(typedBefore, people).length });
  };

  return { textareaRef, tokens, caret, setCaret, addPeople, applyEdit, handlePaste };
}

/** Text with people in it: "@" searches them, pasted employee IDs turn into names, and both show as chips. */
export function PeopleTextarea({ id, value, placeholder, isInvalid, onChange, onBlur }: PeopleTextareaProps) {
  const { textareaRef, tokens, caret, setCaret, addPeople, applyEdit, handlePaste } = usePeopleText({ value, onChange });
  const [isFocused, setIsFocused] = useState(false);
  const [dismissedAt, setDismissedAt] = useState<number | null>(null);
  const mention = findMention(value, caret);

  const options = useEmployeeOptions((employee) => {
    if (!mention) return;
    addPeople([employee]);
    applyEdit(insertPerson(value, mention, toPersonToken(employee)));
  });
  // "@" may also be ordinary text: once whole words match nobody, the list gets out of the way.
  const isOrdinaryText = Boolean(mention?.query.includes(" ")) && !options.list.isRefreshing && options.matches.length === 0;
  const isOpen = isFocused && mention !== null && mention.start !== dismissedAt && !isOrdinaryText;

  const followCaret = (text: string, position: number) => {
    setCaret(position);
    const next = findMention(text, position);
    if (!next) setDismissedAt(null);
    if (next && next.query !== options.list.searchText) options.search(next.query);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    // An input method (Vietnamese, Japanese…) still owns the key.
    if (event.nativeEvent.isComposing) return;
    if (isOpen && options.handleKeyDown(event)) return;
    const { selectionStart, selectionEnd } = event.currentTarget;
    if (event.key !== "Backspace" || selectionStart !== selectionEnd) return;
    const edit = removePersonBefore(value, selectionStart, tokens);
    if (!edit) return;
    event.preventDefault();
    applyEdit(edit);
  };

  return (
    <Popover open={isOpen} onOpenChange={(isOpening) => !isOpening && setDismissedAt(mention?.start ?? null)}>
      <div className="grid w-full rounded-md bg-card">
        <TextBackdrop text={value} tokens={tokens} anchorAt={isOpen ? mention.start : null} />
        <Textarea
          ref={textareaRef}
          id={id}
          rows={VISIBLE_ROWS}
          value={value}
          placeholder={placeholder}
          aria-invalid={isInvalid}
          aria-autocomplete="list"
          aria-controls={isOpen ? options.listId : undefined}
          aria-activedescendant={isOpen ? options.activeOptionId : undefined}
          className="relative resize-none bg-transparent [grid-area:1/1]"
          onChange={(event) => {
            onChange(event.target.value);
            followCaret(event.target.value, event.target.selectionStart);
          }}
          onSelect={(event) => followCaret(event.currentTarget.value, event.currentTarget.selectionStart)}
          onKeyDown={handleKeyDown}
          onPaste={handlePaste}
          onFocus={() => setIsFocused(true)}
          onBlur={() => {
            setIsFocused(false);
            onBlur();
          }}
        />
      </div>
      <PopoverContent
        align="start"
        className="max-h-80 w-96 max-w-[calc(100vw-2rem)] overflow-y-auto data-closed:animate-none"
        // The person goes on typing in the textarea.
        onOpenAutoFocus={(event) => event.preventDefault()}
        onCloseAutoFocus={(event) => event.preventDefault()}
        onMouseDown={(event) => event.preventDefault()}
        onInteractOutside={(event) => event.preventDefault()}
      >
        <EmployeeOptions options={options} />
      </PopoverContent>
    </Popover>
  );
}

/** Lies behind the textarea with exactly the same type and wrapping, and paints the chips. */
function TextBackdrop({ text, tokens, anchorAt }: { text: string; tokens: string[]; anchorAt: number | null }) {
  return (
    <div
      aria-hidden
      className="pointer-events-none min-w-0 border border-transparent px-3 py-2 text-sm break-words whitespace-pre-wrap text-transparent [grid-area:1/1]"
    >
      <Chips text={text.slice(0, anchorAt ?? text.length)} tokens={tokens} />
      {anchorAt !== null && (
        <>
          <PopoverAnchor asChild>
            <span />
          </PopoverAnchor>
          <Chips text={text.slice(anchorAt)} tokens={tokens} />
        </>
      )}
    </div>
  );
}

function Chips({ text, tokens }: { text: string; tokens: string[] }) {
  return splitByPeople(text, tokens).map(({ text: part, isPerson }, index) =>
    isPerson ? (
      <mark key={index} data-slot="person-chip" className="rounded-sm bg-primary/15 text-transparent ring-1 ring-primary/30">
        {part}
      </mark>
    ) : (
      <span key={index}>{part}</span>
    ),
  );
}
