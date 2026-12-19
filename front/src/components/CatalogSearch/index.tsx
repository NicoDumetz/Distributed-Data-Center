import { useInfiniteQuery } from "@tanstack/react-query";
import { Search, X } from "lucide-react";
import { useEffect, useId, useState } from "react";

import { Articles, Users } from "~/api";
import { Field } from "~/components/Field";

export interface Lookup {
  text: string;
  id?: string;
}

interface SearchPage {
  total: number;
  items: { id: string; text: string; detail: string }[];
}

interface Props {
  kind: "user" | "article";
  value: Lookup;
  onChange: (value: Lookup) => void;
  required?: boolean;
  disabled?: boolean;
}

export function CatalogSearch({ kind, value, onChange, required, disabled }: Props) {
  const id = useId();
  const user = kind === "user";
  const [focused, setFocused] = useState(false);
  const [active, setActive] = useState(-1);
  const term = value.text.trim();
  const [search, setSearch] = useState("");
  const open = focused && !value.id && !!term;
  const ready = open && search === term;

  useEffect(() => {
    const timer = setTimeout(() => setSearch(term), 250);
    return () => clearTimeout(timer);
  }, [term]);

  const limit = 20;
  const results = useInfiniteQuery({
    queryKey: [user ? "users" : "articles", "lookup", search],
    enabled: ready,
    retry: false,
    initialPageParam: 0,
    getNextPageParam: (last: SearchPage, _, offset: number) => {
      const next = offset + last.items.length;
      return last.items.length && next < last.total && next <= 10000 ? next : undefined;
    },
    queryFn: async ({ pageParam: offset }): Promise<SearchPage> => {
      if (user) {
        const page = await Users.list({ name: search, offset, limit });
        return {
          total: page.total,
          items: page.items.map(({ uid, name, region }) => ({ id: uid, text: name, detail: region })),
        };
      }
      const page = await Articles.list({ title: search, offset, limit });
      return {
        total: page.total,
        items: page.items.map(({ aid, title, category }) => ({ id: aid, text: title, detail: category })),
      };
    },
  });
  const items = ready ? results.data?.pages.flatMap((page) => page.items) ?? [] : [];
  const more = ready && results.hasNextPage;
  const loadMore = () => {
    if (more && !results.isFetching) void results.fetchNextPage();
  };
  const select = (item: Lookup) => {
    onChange({ text: item.text, id: item.id });
    setActive(-1);
  };
  const status = !ready || results.isPending ? "Searching…" : results.isError ? "Search failed. Try again."
    : !items.length ? "No matches found." : results.isFetchingNextPage ? "Loading more…" : (results.data?.pages[0].total ?? 0) > items.length && !more ? "Refine your search to see more matches." : "";

  return (
    <Field htmlFor={id} label={user ? "User" : "Article"} required={required} className="min-w-0 flex-1">
      <div className="relative">
        <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          id={id}
          className="input pl-9 pr-8"
          role="combobox"
          autoComplete="off"
          aria-autocomplete="list"
          aria-expanded={open}
          aria-controls={open ? id + "-list" : undefined}
          aria-activedescendant={items[active] ? id + "-" + active : undefined}
          placeholder={user ? "Search by name" : "Search by title"}
          required={required}
          disabled={disabled}
          value={value.text}
          ref={(input) => { input?.setCustomValidity(value.text && !value.id ? "Choose a result from the list." : ""); }}
          onFocus={(event) => {
            setFocused(true);
            if (value.id) event.target.select();
          }}
          onBlur={() => { setFocused(false); setActive(-1); }}
          onChange={(event) => {
            onChange({ text: event.target.value });
            setActive(-1);
            setFocused(true);
          }}
          onKeyDown={(event) => {
            if (!open || event.nativeEvent.isComposing) return;
            if (event.key === "Escape") {
              event.stopPropagation();
              setFocused(false);
            } else if (event.key === "Enter" && items[active]) {
              event.preventDefault();
              select(items[active]);
            } else if (items.length && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
              event.preventDefault();
              const next = event.key === "ArrowDown" ? (active + 1) % items.length : active <= 0 ? items.length - 1 : active - 1;
              if (next === items.length - 1) loadMore();
              setActive(next);
              document.getElementById(id + "-" + next)?.scrollIntoView({ block: "nearest" });
            }
          }}
        />
        {value.text && !disabled && (
          <button type="button" aria-label={`Clear ${kind}`} className="absolute right-2 top-1/2 -translate-y-1/2 p-1 text-slate-500 hover:text-slate-900"
            onClick={() => { setActive(-1); onChange({ text: "" }); document.getElementById(id)?.focus(); }}>
            <X className="h-4 w-4" />
          </button>
        )}
        {open && (
          <div onScroll={({ currentTarget: list }) => {
            if (list.scrollTop + list.clientHeight >= list.scrollHeight - 40) loadMore();
          }} className="absolute z-30 mt-1 max-h-60 w-full overflow-y-auto rounded-lg border border-slate-200 bg-white shadow-lg">
            <ul role="listbox" id={id + "-list"} aria-label={user ? "Users" : "Articles"}>
              {items.map((item, index) => (
                <li key={item.id} id={id + "-" + index} role="option" aria-selected={active === index}
                  className="cursor-pointer break-words px-3 py-2 text-sm text-slate-900 hover:bg-slate-50 aria-selected:bg-brand-50"
                  onMouseDown={(event) => event.preventDefault()} onClick={() => select(item)}>
                  {item.text}
                  <div className="text-xs text-slate-500">{item.detail} · {user ? "uid" : "aid"} {item.id}</div>
                </li>
              ))}
            </ul>
            {more && !results.isFetching && (
              <button type="button" tabIndex={-1} className="w-full py-2 text-sm text-brand-700"
                onMouseDown={(event) => event.preventDefault()} onClick={loadMore}>
                Load more
              </button>
            )}
            {status && <p role="status" className="px-3 py-2 text-xs text-slate-500">{status}</p>}
          </div>
        )}
      </div>
    </Field>
  );
}
