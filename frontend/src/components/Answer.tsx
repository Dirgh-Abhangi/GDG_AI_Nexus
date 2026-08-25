import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

/*
  The answer prompt tells the model to pick the shape that reads best: prose for
  a single fact, a list for parallel items, a table when things have several
  attributes to compare. That instruction is worthless if the client prints the
  markdown as literal pipes and asterisks, so the two have to ship together.

  Every element is styled against the same tokens as the rest of the app rather
  than left to browser defaults, which is what stops a rendered table looking
  like it belongs to a different product.
*/

export function Answer({ text, muted = false }: { text: string; muted?: boolean }) {
  return (
    <div className={`text-sm leading-relaxed ${muted ? "text-zinc-400" : "text-zinc-100"}`}>
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={{
          // Paragraphs carry the rhythm; the last one must not add trailing
          // space inside the bubble.
          p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,

          ul: ({ children }) => (
            <ul className="mb-2 ml-1 list-none space-y-1 last:mb-0">{children}</ul>
          ),
          ol: ({ children }) => (
            <ol className="mb-2 ml-5 list-decimal space-y-1 last:mb-0 marker:text-zinc-500">
              {children}
            </ol>
          ),
          li: ({ children, ...props }) => {
            // Unordered items get a drawn marker so the bullet colour is ours.
            const ordered = "index" in props;
            return ordered ? (
              <li className="pl-1">{children}</li>
            ) : (
              <li className="relative pl-4 before:absolute before:left-1 before:top-[0.6em] before:size-1 before:rounded-full before:bg-zinc-600">
                {children}
              </li>
            );
          },

          strong: ({ children }) => (
            <strong className="font-medium text-white">{children}</strong>
          ),
          em: ({ children }) => <em className="text-zinc-300">{children}</em>,

          a: ({ children, href }) => (
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              className="text-accent-300 underline decoration-accent-500/40 underline-offset-2 hover:decoration-accent-400"
            >
              {children}
            </a>
          ),

          code: ({ children }) => (
            <code className="rounded bg-zinc-950/70 px-1 py-0.5 font-mono text-[12px] text-zinc-300">
              {children}
            </code>
          ),

          // Wide tables scroll inside the bubble instead of stretching it.
          table: ({ children }) => (
            <div className="mb-2 overflow-x-auto last:mb-0">
              <table className="w-full border-collapse text-[13px]">{children}</table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="border-b border-zinc-700/70 text-left">{children}</thead>
          ),
          th: ({ children }) => (
            <th className="px-2 py-1.5 text-[11px] font-medium uppercase tracking-wide text-zinc-500">
              {children}
            </th>
          ),
          tbody: ({ children }) => (
            <tbody className="divide-y divide-zinc-800/70">{children}</tbody>
          ),
          td: ({ children }) => <td className="px-2 py-1.5 align-top">{children}</td>,

          blockquote: ({ children }) => (
            <blockquote className="mb-2 border-l-2 border-zinc-700 pl-3 text-zinc-400 last:mb-0">
              {children}
            </blockquote>
          ),
          hr: () => <hr className="my-3 border-zinc-800" />,

          // Headings inside a chat bubble should read as emphasis, not as page
          // structure competing with the app's own hierarchy.
          h1: ({ children }) => <p className="mb-1 font-medium text-white">{children}</p>,
          h2: ({ children }) => <p className="mb-1 font-medium text-white">{children}</p>,
          h3: ({ children }) => <p className="mb-1 font-medium text-white">{children}</p>,
        }}
      >
        {text}
      </Markdown>
    </div>
  );
}
