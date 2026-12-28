"use client";

import { useCallback, useEffect, useState } from "react";

import { ChatWindow } from "@/components/ChatWindow";
import { DocumentList } from "@/components/DocumentList";
import { FileUpload } from "@/components/FileUpload";
import { describe, getDocuments, isAbort } from "@/lib/api";
import type { StoredDocument } from "@/lib/types";

/** The documents on one side, the conversation on the other. */
export function Workspace() {
  const [documents, setDocuments] = useState<StoredDocument[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const found = await getDocuments(signal);
      setDocuments(found);
      setProblem(null);
    } catch (error) {
      if (!isAbort(error)) setProblem(describe(error));
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    // eslint-disable-next-line react-hooks/set-state-in-effect -- only after the server answered
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  function addDocument(document: StoredDocument) {
    setProblem(null);
    setDocuments((all) => [document, ...(all ?? []).filter(({ id }) => id !== document.id)]);
  }

  return (
    <div className="lg:flex">
      <aside className="border-b border-line bg-surface p-4 sm:px-8 lg:sticky lg:top-0 lg:h-dvh lg:w-80 lg:shrink-0 lg:overflow-y-auto lg:border-r lg:border-b-0 lg:p-6">
        <h1 className="text-lg font-semibold tracking-tight">ContextReader</h1>
        <div className="mt-5">
          <FileUpload onUploaded={addDocument} />
        </div>
        <DocumentList documents={documents} problem={problem} onRetry={() => void load()} />
      </aside>
      <main className="flex min-w-0 flex-1 flex-col">
        <ChatWindow hasDocuments={Boolean(documents?.length)} />
      </main>
    </div>
  );
}
