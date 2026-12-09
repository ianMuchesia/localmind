"""3.10b - the answer step in LangChain: retriever | prompt | ChatOllama | parser.

Same SYSTEM rules and the same source labels as our generate.py, so we compare the plumbing, not the prompt.
Run from rag-engine/ with the LangChain venv:
  .venv-lc\\Scripts\\python -m lc_pipeline.chain "How do I restart Redis safely?"
  .venv-lc\\Scripts\\python -m lc_pipeline.chain "..." --show-prompt
"""

from __future__ import annotations

import argparse
import time

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import ChatOllama

from rag.embed_corpus import DATA
from rag.generate import LLM, SYSTEM, check_citations

from .retrieval import PrefixedOllamaEmbeddings, build

CACHE = DATA / "lc-store-recursive.json"   # embedded chunks saved once (data/ is not in git)


def load_store(rebuild: bool = False) -> InMemoryVectorStore:
    """Embedding 196 chunks takes ~1 min, so save the store to a file once and reload it after."""
    embeddings = PrefixedOllamaEmbeddings(model="nomic-embed-text")
    if CACHE.exists() and not rebuild:
        return InMemoryVectorStore.load(str(CACHE), embeddings)
    store = build(prefix=True)
    store.dump(str(CACHE))
    return store


def format_docs(docs: list[Document]) -> str:
    """Same layout as our build_prompt(): [ID] (type, updated date) then the text."""
    return "\n\n".join(f"[{d.metadata['doc_id']}] ({d.metadata['type']}, updated {d.metadata['updated']})\n"
                       f"{d.page_content}" for d in docs)


PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM),                                              # our 5 rules, unchanged
    ("human", "SOURCES:\n\n{context}\n\nQUESTION: {question}"),      # {..} = filled in at run time
])


def make_chain(store: InMemoryVectorStore):
    """The whole RAG answer step as one pipeline. Each | passes the output of one step to the next."""
    retriever = store.as_retriever(search_kwargs={"k": 5,
                                                  "filter": lambda d: d.metadata["status"] == "current"})
    llm = ChatOllama(model=LLM, temperature=0, num_ctx=4096)
    chain = ({"context": retriever | format_docs, "question": RunnablePassthrough()}
             | PROMPT | llm | StrOutputParser())
    return chain, retriever


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="lc_pipeline.chain")
    p.add_argument("questions", nargs="+")
    p.add_argument("--rebuild", action="store_true", help="embed the chunks again (after chunks change)")
    p.add_argument("--show-prompt", action="store_true", help="print exactly what the LLM receives")
    args = p.parse_args(argv)

    store = load_store(args.rebuild)
    chain, retriever = make_chain(store)
    for question in args.questions:
        docs = retriever.invoke(question)                            # again, only to check citations
        sources = list(dict.fromkeys(d.metadata["doc_id"] for d in docs))
        if args.show_prompt:
            for m in PROMPT.invoke({"context": format_docs(docs), "question": question}).to_messages():
                print(f"--- {m.type} ---\n{m.content}\n")
        t = time.perf_counter()
        answer = chain.invoke(question)
        cited, fake = check_citations(answer, sources)
        print(f"\nQ: {question}\nsources {sources}   LLM {time.perf_counter() - t:.1f} s   cited {cited}"
              f"{'   MADE-UP ' + str(fake) if fake else ''}\n{answer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())