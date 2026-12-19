"use client";
import { useState } from "react";
import type { RequestInput } from "@/lib/types";

const CATEGORIES = [
  { value: "laptop", label: "Laptop" },
  { value: "monitor", label: "Monitor" },
  { value: "software", label: "Software" },
  { value: "saas", label: "SaaS" },
  { value: "office equipment", label: "Office equipment" },
  { value: "furniture", label: "Furniture (cần ngoại lệ policy)" },
];
const COST_CENTERS = ["PRODUCT", "ENGINEERING", "HR"];

export const EMPTY_REQUEST: RequestInput = {
  title: "",
  category: "laptop",
  quantity: 1,
  estimated_amount: 0,
  cost_center: "PRODUCT",
  business_justification: "",
};

type Props = {
  initial: RequestInput;
  submitLabel: string;
  pending: boolean;
  onSubmit: (data: RequestInput) => void;
  onCancel?: () => void;
  children?: React.ReactNode;
};

export function RequestForm({ initial, submitLabel, pending, onSubmit, onCancel, children }: Props) {
  // Numbers are kept as text while typing so an empty box does not turn into 0.
  // Only the editable fields are copied, because the API rejects unknown ones.
  const [form, setForm] = useState({
    title: initial.title,
    category: initial.category,
    quantity: String(initial.quantity || ""),
    estimated_amount: String(initial.estimated_amount || ""),
    cost_center: initial.cost_center,
    business_justification: initial.business_justification,
  });
  const categories = CATEGORIES.some((c) => c.value === initial.category)
    ? CATEGORIES
    : [...CATEGORIES, { value: initial.category, label: initial.category }];
  const costCenters = COST_CENTERS.includes(initial.cost_center) ? COST_CENTERS : [...COST_CENTERS, initial.cost_center];

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit({ ...form, quantity: Number(form.quantity), estimated_amount: Number(form.estimated_amount) });
      }}
      className="grid gap-4 md:grid-cols-2"
    >
      <label>
        <span className="field-label">Request title</span>
        <input
          className="field-input"
          required
          minLength={4}
          maxLength={200}
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
        />
      </label>
      <label>
        <span className="field-label">Category</span>
        <select className="field-input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
          {categories.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span className="field-label">Quantity</span>
        <input
          className="field-input"
          type="number"
          inputMode="numeric"
          required
          min={1}
          max={10000}
          step={1}
          value={form.quantity}
          onChange={(e) => setForm({ ...form, quantity: e.target.value })}
        />
      </label>
      <label>
        <span className="field-label">Estimated amount (VND)</span>
        <input
          className="field-input"
          type="number"
          inputMode="numeric"
          required
          min={1}
          max={1_000_000_000_000}
          step={1}
          value={form.estimated_amount}
          onChange={(e) => setForm({ ...form, estimated_amount: e.target.value })}
        />
      </label>
      <label>
        <span className="field-label">Cost center</span>
        <select className="field-input" value={form.cost_center} onChange={(e) => setForm({ ...form, cost_center: e.target.value })}>
          {costCenters.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
      </label>
      <label className="md:col-span-2">
        <span className="field-label">Business justification</span>
        <textarea
          className="field-input min-h-24"
          required
          minLength={10}
          maxLength={4000}
          value={form.business_justification}
          onChange={(e) => setForm({ ...form, business_justification: e.target.value })}
        />
      </label>
      <div className="md:col-span-2">
        {children}
        <div className="mt-2 flex flex-wrap gap-3">
          <button className="btn-primary" disabled={pending}>
            {pending ? "Đang gửi..." : submitLabel}
          </button>
          {onCancel && (
            <button type="button" className="btn-secondary" onClick={onCancel} disabled={pending}>
              Huỷ
            </button>
          )}
        </div>
      </div>
    </form>
  );
}
