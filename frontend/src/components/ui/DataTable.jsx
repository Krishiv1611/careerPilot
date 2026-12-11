import { useState } from 'react';
import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react';
import { cn } from '../../lib/utils.js';
import { Icon } from './Icon.jsx';

export function DataTable({ columns, rows, rowKey = (row) => row.id, onRowClick, caption, className }) {
  const [sort, setSort] = useState(null);
  const column = columns.find(({ key }) => key === sort?.key);
  const shown = column ? [...rows].sort((a, b) => {
    const value = column.sortValue ?? ((row) => row[column.key]);
    const first = value(a);
    const second = value(b);
    const order = typeof first === 'number' && typeof second === 'number'
      ? first - second
      : String(first ?? '').localeCompare(String(second ?? ''), undefined, { numeric: true });
    return sort.direction === 'ascending' ? order : -order;
  }) : rows;

  return (
    <div className={cn('overflow-auto rounded-lg border border-line bg-surface', className)}>
      <table className="w-full text-left text-callout">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead className="sticky top-0 border-b border-line bg-surface text-fg-secondary">
          <tr>
            {columns.map((entry) => {
              const direction = sort?.key === entry.key ? sort.direction : undefined;
              const glyph = direction === 'ascending' ? ArrowUp : direction === 'descending' ? ArrowDown : ChevronsUpDown;
              return (
                <th scope="col" key={entry.key} aria-sort={direction} className="px-4 py-3 font-medium">
                  {entry.sortable ? (
                    <button
                      type="button"
                      className="inline-flex items-center gap-2"
                      onClick={() => setSort({ key: entry.key, direction: direction === 'ascending' ? 'descending' : 'ascending' })}
                    >
                      {entry.label}<Icon as={glyph} />
                    </button>
                  ) : entry.label}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {shown.map((row) => (
            <tr
              key={rowKey(row)}
              className={onRowClick ? 'cursor-pointer hover:bg-surface-sunken' : undefined}
              onClick={onRowClick && (() => onRowClick(row))}
            >
              {columns.map(({ key, render }, index) => {
                const content = render ? render(row) : row[key];
                return (
                  <td key={key} className="px-4 py-3">
                    {index === 0 && onRowClick ? (
                      <button type="button" className="text-left font-medium" onClick={(event) => {
                        event.stopPropagation();
                        onRowClick(row);
                      }}>{content}</button>
                    ) : content}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
