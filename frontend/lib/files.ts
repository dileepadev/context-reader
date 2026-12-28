// The backend's defaults (MAX_UPLOAD_MB and MAX_INPUT_LENGTH). It checks both again.
export const MAX_UPLOAD_MB = 20;
export const MAX_QUESTION_LENGTH = 1000;

export const FILE_TYPES = [".pdf", ".docx", ".txt"];

/** Why a file can't be uploaded, or null when it can. Saves sending it only to be refused. */
export function findProblem(file: { name: string; size: number }): string | null {
  const name = file.name.toLowerCase();
  if (!FILE_TYPES.some((type) => name.endsWith(type))) {
    return "Only PDF, DOCX and TXT files are supported.";
  }
  if (file.size === 0) return "This file is empty.";
  if (file.size > MAX_UPLOAD_MB * 1_000_000) {
    return `This file is larger than ${MAX_UPLOAD_MB} MB.`;
  }
  return null;
}
