/** Repro command builder for one-click trace reproduction. */
export function reproCmd(traceId: string): string {
  return `python -m tools.repro --trace-id ${traceId} --local --run-tests`;
}
