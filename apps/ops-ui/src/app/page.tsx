export default function HomePage() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[50vh] gap-4">
      <h1 className="text-2xl font-bold">Ops UI</h1>
      <p className="text-muted-foreground">Expert trace-first operations dashboard</p>
      <nav className="flex gap-4">
        <a href="/tasksets" className="underline">Tasksets</a>
        <a href="/runs" className="underline">Runs</a>
        <a href="/leaderboard" className="underline">Leaderboard</a>
        <a href="/compare" className="underline">Compare</a>
      </nav>
    </div>
  );
}
