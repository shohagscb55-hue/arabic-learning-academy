"use client";

import { Children, isValidElement, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";

import { AudioButton } from "@/components/audio-button";

const ARABIC = /[؀-ۿ]/;
const LATIN_OR_BENGALI = /[A-Za-zঀ-৿]/;

function plainText(node: ReactNode): string {
  return Children.toArray(node)
    .map((c) => (typeof c === "string" ? c : isValidElement(c) ? plainText((c.props as { children?: ReactNode }).children) : ""))
    .join("");
}

/**
 * Renders Bengali lesson Markdown. A paragraph that is purely Arabic becomes a large RTL line
 * with a listen button; every other block uses dir="auto" so mixed lines lay out correctly.
 */
export function LessonMarkdown({ children }: { children: string }) {
  return (
    <div className="lesson-prose bengali">
      <ReactMarkdown
        components={{
          p({ children: kids }) {
            const text = plainText(kids).trim();
            if (ARABIC.test(text) && !LATIN_OR_BENGALI.test(text)) {
              return (
                <div className="flex items-center justify-end gap-3">
                  <AudioButton text={text} size="icon-sm" />
                  <p data-arabic="true" dir="rtl" lang="ar">
                    {kids}
                  </p>
                </div>
              );
            }
            return <p dir="auto">{kids}</p>;
          },
          li: ({ children: kids }) => <li dir="auto">{kids}</li>,
          h2: ({ children: kids }) => <h2 dir="auto">{kids}</h2>,
          h3: ({ children: kids }) => <h3 dir="auto">{kids}</h3>,
          a: ({ href, children: kids }) => (
            <a href={href} target="_blank" rel="noopener noreferrer" className="text-emerald underline">
              {kids}
            </a>
          ),
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
