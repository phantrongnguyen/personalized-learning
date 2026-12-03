import { BarChart3 } from 'lucide-react';
import type { StudentLearningIndicator } from '@shared/types';

const metrics: Record<string, { label: string; unit: string }> = {
  clicks_recent_7: { label: 'Tương tác 7 ngày gần nhất', unit: 'lượt' },
  clicks_recent_30: { label: 'Tương tác 30 ngày gần nhất', unit: 'lượt' },
  days_since_last_activity: { label: 'Từ lần hoạt động cuối', unit: 'ngày' },
  submission_rate: { label: 'Tỷ lệ nộp bài đến hạn', unit: '%' },
  late_submissions_to_t: { label: 'Bài nộp sau hạn chung', unit: 'bài' },
  total_clicks_to_t: { label: 'Tổng tương tác VLE', unit: 'lượt' },
  clicks_resource_to_t: { label: 'Tương tác với tài liệu', unit: 'lượt' },
  clicks_url_to_t: { label: 'Tương tác với liên kết ngoài', unit: 'lượt' },
  active_days_to_t: { label: 'Số ngày có hoạt động', unit: 'ngày' },
  active_day_ratio: { label: 'Tỷ lệ ngày hoạt động', unit: '%' },
  assessments_submitted_to_t: { label: 'Số bài đến hạn đã nộp', unit: 'bài' },
};
const numberFormat = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 });

function valueLabel(value: number, unit: string) {
  return unit === '%' ? `${numberFormat.format(value * 100)}%` : `${numberFormat.format(value)} ${unit}`;
}

function IndicatorRow({ indicator, selected }: { indicator: StudentLearningIndicator; selected: boolean }) {
  const { key, value, reference, observations } = indicator;
  const { label, unit } = metrics[key];
  const maximum = unit === '%' ? 1 : Math.max(value, reference ?? 0, 1);
  const observed = observations != null && key === 'submission_rate'
    ? ` (${Math.round(observations * value)}/${observations} bài)` : '';

  return (
    <li data-indicator={key} className={`rounded-md border px-3 py-2.5 ${
      selected ? 'border-brand-500/60 bg-brand-500/10' : 'border-transparent'
    }`}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1">
        <p className="text-xs font-semibold text-slate-200">{label}</p>
        <span className={`text-[11px] font-medium text-brand-400 ${selected ? '' : 'invisible'}`}>Căn cứ gợi ý</span>
      </div>
      <dl className="mt-1.5 space-y-1">
        <div>
          <dt className="sr-only">Bạn</dt>
          <dd className={`grid items-center gap-x-3 text-xs tabular-nums text-slate-200 ${reference == null ? '' : 'grid-cols-[minmax(0,1fr)_6.5rem]'}`}>
            {reference != null && (
              <span className="block h-2 rounded-sm bg-slate-500/15" aria-hidden="true">
                <span className="block h-full rounded-sm bg-rose-400" style={{ width: `${100 * value / maximum}%` }} />
              </span>
            )}
            <span className={reference == null ? '' : 'text-right'}>{valueLabel(value, unit)}{observed}</span>
          </dd>
        </div>
        {reference != null && (
          <div>
            <dt className="sr-only">Nhóm tham chiếu</dt>
            <dd className="grid grid-cols-[minmax(0,1fr)_6.5rem] items-center gap-x-3 text-xs tabular-nums text-slate-400">
              <span className="block h-2 rounded-sm bg-slate-500/15" aria-hidden="true">
                <span className="block h-full rounded-sm bg-emerald-400" style={{ width: `${100 * reference / maximum}%` }} />
              </span>
              <span className="text-right">{valueLabel(reference, unit)}</span>
            </dd>
          </div>
        )}
      </dl>
    </li>
  );
}

export function StudentLearningComparison({ indicators, referenceSize, selectedKeys }: {
  indicators: StudentLearningIndicator[];
  referenceSize?: number | null;
  selectedKeys: string[];
}) {
  const rows = indicators.filter((indicator) => Object.prototype.hasOwnProperty.call(metrics, indicator.key));
  const hasReference = rows.some((indicator) => indicator.reference != null);

  return (
    <section id="student-learning-comparison" aria-labelledby="student-comparison-title" className="mt-4 border-y border-slate-800 py-3">
      <h4 id="student-comparison-title" className="flex items-center gap-2 text-sm font-semibold text-white">
        <BarChart3 className="h-4 w-4 shrink-0 text-brand-400" aria-hidden="true" />
        Đối chiếu chỉ số học tập
      </h4>
      {rows.length ? (
        <>
          {hasReference ? (
            <>
              <p className="mt-1 text-xs text-slate-400">
                Trung vị nhóm Distinction trong tập huấn luyện OULAD ({referenceSize} sinh viên cùng học phần, cùng kỳ) tại mốc 75%.
              </p>
              <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-300" aria-hidden="true">
                <span className="flex items-center gap-1.5"><span className="h-2 w-3 rounded-sm bg-rose-400" />Bạn</span>
                <span className="flex items-center gap-1.5"><span className="h-2 w-3 rounded-sm bg-emerald-400" />Nhóm tham chiếu</span>
              </div>
            </>
          ) : <p className="mt-1 text-xs text-slate-400">Chưa có nhóm tham chiếu phù hợp cho học phần này.</p>}
          <ul className="mt-2">
            {rows.map((indicator) => (
              <IndicatorRow key={indicator.key} indicator={indicator} selected={selectedKeys.includes(indicator.key)} />
            ))}
          </ul>
        </>
      ) : <p className="mt-1 text-xs text-slate-400">Chưa có chỉ số đã xác minh tại mốc 75% để đối chiếu.</p>}
    </section>
  );
}
