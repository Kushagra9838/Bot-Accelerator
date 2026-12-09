import { formatDay } from "@/lib/format";

/**
 * Single-series daily bar chart in plain HTML: bars on a zero baseline, faint gridlines, a hover
 * tooltip per day, and a visually hidden table for screen readers.
 */
export function DailyBars({ data, unit }: { data: { date: string; count: number }[]; unit: string }) {
  const max = Math.max(...data.map((d) => d.count), 0);
  // Round the axis up to a "nice" number so gridline labels are readable.
  const step = 10 ** Math.max(0, Math.floor(Math.log10(Math.max(max, 1))));
  const top = Math.max(Math.ceil(max / step) * step, 4);
  const ticks = [top, top / 2, 0];

  return (
    <figure className="flex flex-col gap-2">
      <div className="grid grid-cols-[auto_1fr] gap-x-3">
        <div className="flex h-44 flex-col justify-between text-right text-[11px] text-muted-foreground tabular-nums">
          {ticks.map((t) => (
            <span key={t} className="-my-1.5 leading-3">
              {Number.isInteger(t) ? t : t.toFixed(1)}
            </span>
          ))}
        </div>
        <div className="relative h-44">
          {ticks.map((t, i) => (
            <div
              key={t}
              aria-hidden
              className="absolute inset-x-0 border-t border-dashed border-border data-[base=true]:border-solid data-[base=true]:border-foreground/20"
              data-base={i === ticks.length - 1}
              style={{ top: `${(i / (ticks.length - 1)) * 100}%` }}
            />
          ))}
          <div className="absolute inset-0 flex items-end gap-0.5" aria-hidden>
            {data.map((d) => (
              <div key={d.date} className="group relative flex h-full flex-1 items-end justify-center">
                <div
                  className="w-full max-w-7 rounded-t-[4px] bg-foreground/85 transition-colors group-hover:bg-foreground"
                  style={{ height: d.count ? `max(${(d.count / top) * 100}%, 2px)` : 0 }}
                />
                <div className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 hidden -translate-x-1/2 rounded-md border bg-popover px-2 py-1 text-xs whitespace-nowrap text-popover-foreground shadow-md group-hover:block">
                  <span className="font-medium tabular-nums">{d.count}</span>{" "}
                  <span className="text-muted-foreground">
                    {unit} · {formatDay(d.date)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
        <div />
        <div className="mt-2 flex justify-between text-[11px] text-muted-foreground" aria-hidden>
          <span>{data.length > 0 && formatDay(data[0].date)}</span>
          <span>{data.length > 0 && formatDay(data[data.length - 1].date)}</span>
        </div>
      </div>
      <table className="sr-only">
        <caption>
          {unit} per day
        </caption>
        <tbody>
          {data.map((d) => (
            <tr key={d.date}>
              <th scope="row">{formatDay(d.date)}</th>
              <td>{d.count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
