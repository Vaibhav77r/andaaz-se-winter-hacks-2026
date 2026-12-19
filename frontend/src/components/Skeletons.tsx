export function RecipeCardSkeleton() {
  return (
    <div className="editorial-card overflow-hidden rounded-3xl p-4 animate-pulse">
      <div className="h-48 w-full rounded-2xl bg-[#EFE6D8]" />
      <div className="mt-4 h-4 w-24 rounded-full bg-[#EFE6D8]" />
      <div className="mt-3 h-7 w-3/4 rounded-lg bg-[#EFE6D8]" />
      <div className="mt-2 h-4 w-1/2 rounded-lg bg-[#EFE6D8]" />
      <div className="mt-4 flex gap-2">
        <div className="h-6 w-20 rounded-full bg-[#EFE6D8]" />
        <div className="h-6 w-20 rounded-full bg-[#EFE6D8]" />
      </div>
    </div>
  );
}
