"use client";

import { useEffect, useRef, useState, type DragEvent } from "react";

import { describe, isAbort, uploadDocument } from "@/lib/api";
import { FILE_TYPES, findProblem, MAX_UPLOAD_MB } from "@/lib/files";
import type { StoredDocument } from "@/lib/types";

type Upload = {
  id: number;
  name: string;
  state: "waiting" | "uploading" | "known" | "failed";
  problem?: string;
};

let nextId = 0;

/** Drop files or pick them. They are sent one after the other. */
export function FileUpload({ onUploaded }: { onUploaded: (document: StoredDocument) => void }) {
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [dragging, setDragging] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const queue = useRef<Promise<void>>(Promise.resolve());
  const page = useRef<AbortController>(null);

  useEffect(() => {
    page.current = new AbortController();
    // A file dropped next to the box would otherwise replace the page.
    const keepPage = (event: Event) => event.preventDefault();
    window.addEventListener("dragover", keepPage);
    window.addEventListener("drop", keepPage);
    return () => {
      page.current?.abort();
      window.removeEventListener("dragover", keepPage);
      window.removeEventListener("drop", keepPage);
    };
  }, []);

  function change(id: number, values: Partial<Upload>) {
    setUploads((all) => all.map((item) => (item.id === id ? { ...item, ...values } : item)));
  }

  function remove(id: number) {
    setUploads((all) => all.filter((item) => item.id !== id));
  }

  async function upload(id: number, file: File) {
    change(id, { state: "uploading" });
    try {
      const { document, created } = await uploadDocument(file, page.current?.signal);
      if (created) {
        // It moves to the list of documents.
        remove(id);
        setAnnouncement(`${document.filename} is ready for questions`);
      } else {
        change(id, { state: "known" });
      }
      onUploaded(document);
    } catch (error) {
      if (!isAbort(error)) change(id, { state: "failed", problem: describe(error) });
    }
  }

  function add(files: FileList | null) {
    const added = [...(files ?? [])].map((file) => {
      const problem = findProblem(file) ?? undefined;
      const state: Upload["state"] = problem ? "failed" : "waiting";
      return { file, item: { id: nextId++, name: file.name, state, problem } };
    });
    setUploads((all) => [
      ...all.filter((item) => item.state !== "known"),
      ...added.map(({ item }) => item),
    ]);
    for (const { file, item } of added) {
      if (!item.problem) queue.current = queue.current.then(() => upload(item.id, file));
    }
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    add(event.dataTransfer.files);
  }

  return (
    <div>
      <label
        onDragOver={() => setDragging(true)}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
        className={`flex cursor-pointer flex-col items-center gap-1 rounded-xl border-2 border-dashed px-4 py-6 text-center transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent ${dragging ? "border-accent bg-accent-soft" : "border-field hover:border-accent hover:bg-sunken"}`}
      >
        <input
          type="file"
          multiple
          accept={FILE_TYPES.join(",")}
          className="sr-only"
          onChange={(event) => {
            add(event.target.files);
            event.target.value = ""; // so the same file can be picked again
          }}
        />
        <span className="font-medium text-accent">Add documents</span>
        <span className="text-sm text-muted">
          Drop files here or browse. PDF, DOCX or TXT, up to {MAX_UPLOAD_MB} MB.
        </span>
      </label>

      <p role="status" className="sr-only">
        {announcement}
      </p>
      <ul aria-live="polite" aria-label="Uploads" className="mt-3 space-y-2 empty:hidden">
        {uploads.map((item) => (
          <li
            key={item.id}
            className={`flex items-start gap-2 rounded-lg px-3 py-2 text-sm ${item.state === "failed" ? "bg-danger-soft text-danger" : "bg-sunken"}`}
          >
            <div className="min-w-0 flex-1">
              <p className="truncate font-medium">{item.name}</p>
              <p className={item.state === "failed" ? "" : "text-muted"}>{explain(item)}</p>
            </div>
            {item.state === "failed" && (
              <button
                type="button"
                aria-label={`Dismiss ${item.name}`}
                onClick={() => remove(item.id)}
                className="-mr-1 flex size-7 shrink-0 items-center justify-center rounded text-lg leading-none"
              >
                ×
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function explain({ state, problem }: Upload): string {
  if (state === "waiting") return "Waiting";
  if (state === "uploading") return "Reading and indexing…";
  if (state === "known") return "Was already here";
  return problem ?? "Something went wrong. Try again.";
}
