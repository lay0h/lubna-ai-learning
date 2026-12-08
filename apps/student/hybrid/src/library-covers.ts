const covers = import.meta.glob('../assets/library/*.webp', {
  eager: true, import: 'default', query: '?inline',
}) as Record<string, string>;

export function libraryCover(bookId: string) {
  return covers[`../assets/library/${bookId}.webp`];
}
