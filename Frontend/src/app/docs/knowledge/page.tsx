import type { Metadata } from "next";

import { A, C, Callout, Doc, DocHeader, H2, H3, P, Steps, Table, Ul } from "@/components/docs/prose";

export const metadata: Metadata = { title: "Knowledge base" };

export default function KnowledgeDocs() {
  return (
    <Doc href="/docs/knowledge">
      <DocHeader
        title="Knowledge base"
        lead="Upload documents and the bot answers from them. For each message, BOT finds the most relevant passages and gives them to the model."
      />

      <H2>Set it up</H2>
      <Steps
        items={[
          <>
            Make sure there&apos;s an <strong>OpenAI or Gemini</strong> provider key (used to index documents, see{" "}
            <A href="/docs/provider-keys">Provider keys</A>).
          </>,
          <>Bot → <strong>Knowledge</strong> → pick the <strong>Embedding provider</strong>.</>,
          <>Choose what the knowledge is for (a profile, below).</>,
          <>
            <strong>Upload document</strong>. Wait until it shows <strong>Ready</strong>.
          </>,
          <>
            Turn on <strong>Use knowledge base</strong> and save.
          </>,
          <>Check results with <strong>Test search</strong> (below).</>,
        ]}
      />

      <H2>Documents</H2>
      <Table
        head={["", ""]}
        rows={[
          ["File types", <>PDF, Word (<C>.docx</C>), <C>.txt</C>, <C>.md</C></>],
          ["Size", "Up to 25 MB per file"],
          ["Duplicates", "The same file can't be uploaded twice to one bot"],
          ["Not supported", "Scanned PDFs without selectable text, password-protected PDFs, non-UTF-8 text files"],
        ]}
      />
      <H3>Status</H3>
      <Table
        head={["Status", "Meaning"]}
        rows={[
          ["Queued", "Uploaded, waiting to be processed."],
          ["Processing", "Text is being extracted, split into chunks and indexed."],
          ["Ready", "Searchable. The row shows how many chunks it has."],
          ["Failed", "The reason is shown under the file name. Fix it, then Reprocess (or upload a fixed file)."],
        ]}
      />
      <P>
        The <C>⋯</C> menu on a document: <strong>View text</strong> (the extracted chunks, to check extraction),{" "}
        <strong>Reprocess</strong> and <strong>Delete</strong>.
      </P>
      <Callout type="tip">
        Documents with clear headings work best: each chunk keeps its section title (e.g. <C>Warranty &gt; Hybrid battery</C>),
        which helps the right passage get found.
      </Callout>

      <H2>Profiles</H2>
      <P>A profile fills in the search settings for a kind of content. You can still change each value afterwards.</P>
      <Table
        head={["Profile", "Best for", "Chunk size", "Results", "Min. similarity", "Extras"]}
        rows={[
          ["General", "Websites, company info, mixed documents", "1,200", "5", "0.25", "—"],
          ["FAQ & support", "FAQs, policies, return and warranty rules", "600", "4", "0.35", "—"],
          ["Product catalog", "Model lineups, price lists, specs, inventory", "800", "8", "0.20", "Hybrid search"],
          ["Manuals & long documents", "Manuals, handbooks, technical guides", "1,500", "6", "0.25", "1 passage of context"],
        ]}
      />

      <H2>Settings</H2>
      <Table
        head={["Setting", "Range", "What it does"]}
        rows={[
          ["Use knowledge base", "On / off", "Off = the bot answers from its prompt and tools only."],
          ["Results to retrieve", "1 – 20", "How many passages the model gets per message. More = broader answers, higher cost."],
          ["Minimum similarity", "0 – 1", "Passages scoring below this are ignored. Raise it if answers include unrelated text."],
          ["Hybrid search", "On / off", "Also matches exact words (model names, SKUs, codes). Exact matches are kept even below the similarity threshold."],
          ["Surrounding context", "Off, 1 or 2", "Adds neighbouring passages to each result so step-by-step text isn't cut off."],
          ["Chunk size", "300 – 3,000 characters", "Size of each passage. Small = precise answers; large = more context."],
          ["Overlap", "0 – 600 characters", "Text shared between neighbouring chunks. At most half the chunk size."],
        ]}
      />
      <Callout type="warning">
        Changing the <strong>embedding provider</strong>, <strong>chunk size</strong> or <strong>overlap</strong> re-processes
        every document of the bot when you save. The bot keeps answering meanwhile.
      </Callout>

      <H2>Test search</H2>
      <P>
        Type a question a visitor would ask and click <strong>Search</strong>. You see the passages the bot would get, each
        with a similarity score (1 = same meaning). It uses the settings currently on screen, so you can tune before saving.
      </P>
      <Table
        head={["You see", "Try"]}
        rows={[
          ["The right passage isn't listed", "Lower Minimum similarity, raise Results to retrieve, or turn on Hybrid search for names and codes."],
          ["Unrelated passages are listed", "Raise Minimum similarity."],
          ["The right passage is cut off mid-explanation", "Turn on Surrounding context or increase Chunk size."],
          ["“No chunks scored at or above …”", "Lower Minimum similarity, or check the document is Ready."],
        ]}
      />

      <H2>Good to know</H2>
      <Ul>
        <li>The bot is told to say it doesn&apos;t know when the passages don&apos;t contain the answer, instead of guessing.</li>
        <li>Answers through the chat API include the sources used (file, section, page).</li>
        <li>To update a document, delete the old version and upload the new one.</li>
      </Ul>
    </Doc>
  );
}
