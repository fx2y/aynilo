import { describe, it, expect, vi, afterEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useListKeyboardNav } from "@/hooks/use-keyboard-nav";

function fire(key: string, options: KeyboardEventInit = {}) {
  document.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, ...options }));
}

describe("useListKeyboardNav", () => {
  afterEach(() => vi.restoreAllMocks());

  it("j increments selectedIndex", () => {
    const onSelect = vi.fn();
    renderHook(() =>
      useListKeyboardNav({ count: 5, selectedIndex: 0, onSelectIndex: onSelect })
    );
    act(() => fire("j"));
    expect(onSelect).toHaveBeenCalledWith(1);
  });

  it("k decrements selectedIndex", () => {
    const onSelect = vi.fn();
    renderHook(() =>
      useListKeyboardNav({ count: 5, selectedIndex: 3, onSelectIndex: onSelect })
    );
    act(() => fire("k"));
    expect(onSelect).toHaveBeenCalledWith(2);
  });

  it("j clamps at count-1", () => {
    const onSelect = vi.fn();
    renderHook(() =>
      useListKeyboardNav({ count: 3, selectedIndex: 2, onSelectIndex: onSelect })
    );
    act(() => fire("j"));
    expect(onSelect).toHaveBeenCalledWith(2); // clamped
  });

  it("k clamps at 0", () => {
    const onSelect = vi.fn();
    renderHook(() =>
      useListKeyboardNav({ count: 5, selectedIndex: 0, onSelectIndex: onSelect })
    );
    act(() => fire("k"));
    expect(onSelect).toHaveBeenCalledWith(0); // clamped
  });

  it("disabled when INPUT is focused", () => {
    const onSelect = vi.fn();
    const input = document.createElement("input");
    document.body.appendChild(input);
    input.focus();

    renderHook(() =>
      useListKeyboardNav({ count: 5, selectedIndex: 0, onSelectIndex: onSelect })
    );
    act(() => fire("j"));
    expect(onSelect).not.toHaveBeenCalled();

    document.body.removeChild(input);
  });

  it("disabled when TEXTAREA is focused", () => {
    const onSelect = vi.fn();
    const ta = document.createElement("textarea");
    document.body.appendChild(ta);
    ta.focus();

    renderHook(() =>
      useListKeyboardNav({ count: 5, selectedIndex: 2, onSelectIndex: onSelect })
    );
    act(() => fire("k"));
    expect(onSelect).not.toHaveBeenCalled();

    document.body.removeChild(ta);
  });

  it("cleans up listener on unmount", () => {
    const onSelect = vi.fn();
    const { unmount } = renderHook(() =>
      useListKeyboardNav({ count: 5, selectedIndex: 0, onSelectIndex: onSelect })
    );
    unmount();
    act(() => fire("j"));
    expect(onSelect).not.toHaveBeenCalled();
  });
});
