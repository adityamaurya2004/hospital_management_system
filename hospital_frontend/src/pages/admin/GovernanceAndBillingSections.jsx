import React, { useState } from 'react';
import { Settings } from 'lucide-react';
import { downloadPrivateFile } from '../../services/apiClient';
import { authApi, hospitalApi } from '../../services/hmsApi';
import { Badge, Modal } from '../../components/CommonUI';
import { extractApiError, formatCurrency, formatDate, formatDateTime } from '../../utils/formatters';

export function AdminMedicalAuditSection({ medicalRecords, showToast, loadCore }) {
  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Medical Records (Read-Only Super Admin Audit View)</h2>
          <p className="card-subtitle">Viewing individual records creates an immutable clinical audit entry</p>
        </div>
      </div>
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>Record No</th><th>Patient (UHID)</th><th>Doctor</th><th>Diagnosis</th><th>Visit Date</th><th>Audit Action</th></tr></thead>
          <tbody>
            {medicalRecords.map((m) => (
              <tr key={m.id}>
                <td><strong>{m.record_number}</strong></td>
                <td>{m.patient_name} ({m.patient_uhid})</td>
                <td>Dr. {m.doctor_name}</td>
                <td>{m.diagnosis}</td>
                <td>{formatDateTime(m.visit_date)}</td>
                <td>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={async () => {
                      await hospitalApi.getMedicalRecord(m.id);
                      showToast(`Logged audited access for ${m.record_number}.`);
                      loadCore();
                    }}
                  >
                    Log Audit Inspect
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminBillingSection({ hospital, invoices, payments, showToast, loadCore }) {
  const [discountModal, setDiscountModal] = useState(null);
  const [discountForm, setDiscountForm] = useState({ discount_amount: '', discount_reason: '' });
  const [refundModal, setRefundModal] = useState(null);
  const [refundForm, setRefundForm] = useState({ amount: '', reason: '' });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header"><h2 className="card-title">Invoices &amp; Authorized Discounts</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Invoice No</th><th>Patient</th><th>Total</th><th>Discount</th><th>Balance</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {invoices.map((inv) => (
                <tr key={inv.id}>
                  <td><strong>{inv.invoice_number}</strong></td>
                  <td>{inv.patient_name} ({inv.patient_uhid})</td>
                  <td>{formatCurrency(inv.total_amount, hospital.currency_symbol)}</td>
                  <td>{formatCurrency(inv.discount_amount, hospital.currency_symbol)}</td>
                  <td><strong>{formatCurrency(inv.balance_due, hospital.currency_symbol)}</strong></td>
                  <td><Badge status={inv.status} /></td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      <button type="button" className="btn btn-outline btn-sm" onClick={() => downloadPrivateFile(`/billing/invoices/${inv.id}/pdf/`, `${inv.invoice_number}.pdf`)}>PDF</button>
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        onClick={async () => {
                          try {
                            const res = await hospitalApi.sendInvoiceEmail(inv.id);
                            showToast(res.data?.detail || 'Bill emailed from server.');
                          } catch (err) {
                            showToast(extractApiError(err, 'Failed to email bill.'), 'error');
                          }
                        }}
                      >
                        Email Bill
                      </button>
                      {Number(inv.balance_due) > 0 ? (
                        <button type="button" className="btn btn-primary btn-sm" onClick={() => setDiscountModal(inv)}>Authorize Discount</button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">Payment Transactions &amp; Refunds</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Transaction ID</th><th>Patient</th><th>Method</th><th>Amount</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {payments.map((p) => (
                <tr key={p.id}>
                  <td><strong>{p.transaction_id}</strong></td>
                  <td>{p.patient_name} ({p.patient_uhid})</td>
                  <td>{p.payment_method}</td>
                  <td>{formatCurrency(p.amount, hospital.currency_symbol)}</td>
                  <td><Badge status={p.status} /></td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      {p.receipt ? (
                        <>
                          <button type="button" className="btn btn-outline btn-sm" onClick={() => downloadPrivateFile(`/billing/payments/${p.id}/receipt-pdf/`, `${p.receipt.receipt_number}.pdf`)}>Receipt</button>
                          <button
                            type="button"
                            className="btn btn-outline btn-sm"
                            onClick={async () => {
                              try {
                                const res = await hospitalApi.sendPaymentReceiptEmail(p.id);
                                showToast(res.data?.detail || 'Receipt emailed from server.');
                              } catch (err) {
                                showToast(extractApiError(err, 'Failed to email receipt.'), 'error');
                              }
                            }}
                          >
                            Email Receipt
                          </button>
                        </>
                      ) : null}
                      {p.status === 'VERIFIED' ? (
                        <button type="button" className="btn btn-danger btn-sm" onClick={() => { setRefundModal(p); setRefundForm({ amount: String(p.amount), reason: '' }); }}>Refund</button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={Boolean(discountModal)} title="Authorize Billing Discount" onClose={() => setDiscountModal(null)}>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await hospitalApi.applyDiscount(discountModal.id, discountForm);
              showToast('Authorized discount applied.');
              setDiscountModal(null);
              loadCore();
            } catch (err) { showToast(extractApiError(err), 'error'); }
          }}
          style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
        >
          <input type="number" step="0.01" min="0" className="input" placeholder="Discount Amount" required value={discountForm.discount_amount} onChange={(e) => setDiscountForm({ ...discountForm, discount_amount: e.target.value })} />
          <input className="input" placeholder="Authorization Reason *" required value={discountForm.discount_reason} onChange={(e) => setDiscountForm({ ...discountForm, discount_reason: e.target.value })} />
          <button type="submit" className="btn btn-primary">Apply Discount</button>
        </form>
      </Modal>

      <Modal open={Boolean(refundModal)} title="Process Payment Refund" onClose={() => setRefundModal(null)}>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await hospitalApi.refundPayment(refundModal.id, refundForm);
              showToast('Refund processed and email notification sent.');
              setRefundModal(null);
              loadCore();
            } catch (err) { showToast(extractApiError(err), 'error'); }
          }}
          style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
        >
          <input type="number" step="0.01" min="0.01" className="input" placeholder="Refund Amount" required value={refundForm.amount} onChange={(e) => setRefundForm({ ...refundForm, amount: e.target.value })} />
          <textarea className="textarea" placeholder="Refund Reason *" required value={refundForm.reason} onChange={(e) => setRefundForm({ ...refundForm, reason: e.target.value })} />
          <button type="submit" className="btn btn-danger">Confirm Refund</button>
        </form>
      </Modal>
    </div>
  );
}

export function AdminExpensesSection({ hospital, expenses, showToast, loadCore }) {
  const [expenseForm, setExpenseForm] = useState({
    category: 'SUPPLIES',
    title: '',
    amount: '',
    expense_date: new Date().toISOString().slice(0, 10),
    notes: '',
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header"><h2 className="card-title">Record Operational Expense (Super Admin)</h2></div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await hospitalApi.createExpense(expenseForm);
              showToast('Expense recorded.');
              setExpenseForm({ category: 'SUPPLIES', title: '', amount: '', expense_date: new Date().toISOString().slice(0, 10), notes: '' });
              loadCore();
            } catch (err) { showToast(extractApiError(err), 'error'); }
          }}
          className="form-grid"
        >
          <div className="form-group">
            <label className="form-label">Category</label>
            <select className="select" value={expenseForm.category} onChange={(e) => setExpenseForm({ ...expenseForm, category: e.target.value })}>
              <option value="SALARIES">Staff Salaries</option>
              <option value="EQUIPMENT">Medical Equipment</option>
              <option value="UTILITIES">Utilities &amp; Power</option>
              <option value="SUPPLIES">Medical Supplies</option>
              <option value="MAINTENANCE">Maintenance</option>
              <option value="OTHER">Other</option>
            </select>
          </div>
          <div className="form-group"><label className="form-label">Title *</label><input className="input" required value={expenseForm.title} onChange={(e) => setExpenseForm({ ...expenseForm, title: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Amount *</label><input type="number" step="0.01" className="input" required value={expenseForm.amount} onChange={(e) => setExpenseForm({ ...expenseForm, amount: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Date</label><input type="date" className="input" required value={expenseForm.expense_date} onChange={(e) => setExpenseForm({ ...expenseForm, expense_date: e.target.value })} /></div>
          <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Save Expense</button></div>
        </form>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">Expense Ledger</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Ref</th><th>Date</th><th>Category</th><th>Title</th><th>Amount</th><th>Recorded By</th></tr></thead>
            <tbody>
              {expenses.map((ex) => (
                <tr key={ex.id}>
                  <td><strong>{ex.expense_number}</strong></td><td>{formatDate(ex.expense_date)}</td><td>{ex.category}</td>
                  <td>{ex.title}</td><td>{formatCurrency(ex.amount, hospital.currency_symbol)}</td><td>{ex.recorded_by_name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function AdminEmailsSection({ emailLogs }) {
  return (
    <div className="card">
      <div className="card-header"><h2 className="card-title">Email Notification Queue &amp; Delivery Audit</h2></div>
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>Event</th><th>Recipient</th><th>UHID</th><th>Ref</th><th>Status</th><th>Sent At</th></tr></thead>
          <tbody>
            {emailLogs.map((em) => (
              <tr key={em.id}>
                <td>{em.event_type}</td><td>{em.recipient_email}</td><td>{em.patient_uhid || '-'}</td><td>{em.reference_number || '-'}</td>
                <td><Badge status={em.status === 'SENT' ? 'AVAILABLE' : em.status === 'FAILED' ? 'OCCUPIED' : 'PENDING'} label={em.status} /></td>
                <td>{formatDateTime(em.sent_at || em.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminAuditSection({ auditLogs }) {
  return (
    <div className="card">
      <div className="card-header"><h2 className="card-title">Immutable System &amp; Staff Audit Logs</h2></div>
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>Timestamp</th><th>Actor</th><th>Role</th><th>Action</th><th>Resource</th><th>UHID</th><th>IP</th></tr></thead>
          <tbody>
            {auditLogs.map((log) => (
              <tr key={log.id}>
                <td>{formatDateTime(log.created_at)}</td>
                <td>{log.actor_email}</td>
                <td>{log.actor_role}</td>
                <td><strong>{log.action}</strong></td>
                <td>{log.resource_type}</td>
                <td>{log.patient_uhid || '-'}</td>
                <td>{log.ip_address || '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminSettingsSection({ settingsForm, setSettingsForm, refreshHospitalConfig, showToast }) {
  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Hospital Settings (Super Admin Only)</h2>
          <p className="card-subtitle">Configure hospital contact numbers, WhatsApp Click-to-Chat number, billing rules, and policies</p>
        </div>
        <Settings size={20} color="var(--brand-primary)" />
      </div>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            const res = await authApi.updateHospitalSettings(settingsForm);
            setSettingsForm(res.data);
            await refreshHospitalConfig();
            showToast('Hospital settings updated.');
          } catch (err) { showToast(extractApiError(err), 'error'); }
        }}
        className="form-grid"
      >
        <div className="form-group"><label className="form-label">Hospital Name</label><input className="input" required value={settingsForm.hospital_name || ''} onChange={(e) => setSettingsForm({ ...settingsForm, hospital_name: e.target.value })} /></div>
        <div className="form-group"><label className="form-label">Tagline</label><input className="input" value={settingsForm.tagline || ''} onChange={(e) => setSettingsForm({ ...settingsForm, tagline: e.target.value })} /></div>
        <div className="form-group"><label className="form-label">Established Year</label><input type="number" min="1850" max="2100" className="input" value={settingsForm.established_year ?? 2012} onChange={(e) => setSettingsForm({ ...settingsForm, established_year: Number(e.target.value) })} /></div>
        <div className="form-group full"><label className="form-label">About Us Overview</label><textarea rows={3} className="input" value={settingsForm.about_us || ''} onChange={(e) => setSettingsForm({ ...settingsForm, about_us: e.target.value })} /></div>
        <div className="form-group"><label className="form-label">Official Hospital WhatsApp Number</label><input className="input" value={settingsForm.whatsapp_number || ''} onChange={(e) => setSettingsForm({ ...settingsForm, whatsapp_number: e.target.value })} /></div>
        <div className="form-group"><label className="form-label">Official Hospital Calling Number</label><input className="input" value={settingsForm.calling_number || ''} onChange={(e) => setSettingsForm({ ...settingsForm, calling_number: e.target.value })} /></div>
        <div className="form-group"><label className="form-label">Hospital Email</label><input type="email" className="input" value={settingsForm.email || ''} onChange={(e) => setSettingsForm({ ...settingsForm, email: e.target.value })} /></div>
        <div className="form-group"><label className="form-label">Emergency Number</label><input className="input" value={settingsForm.emergency_number || ''} onChange={(e) => setSettingsForm({ ...settingsForm, emergency_number: e.target.value })} /></div>
        <div className="form-group full"><label className="form-label">Address</label><input className="input" value={settingsForm.address || ''} onChange={(e) => setSettingsForm({ ...settingsForm, address: e.target.value })} /></div>
        <div className="form-group"><label className="form-label">Tax Rate (%)</label><input type="number" step="0.01" className="input" value={settingsForm.tax_rate_percent ?? '0.00'} onChange={(e) => setSettingsForm({ ...settingsForm, tax_rate_percent: e.target.value })} /></div>
        <div className="form-group"><label className="form-label">Cancel Notice Hours</label><input type="number" className="input" value={settingsForm.appointment_cancel_hours ?? 2} onChange={(e) => setSettingsForm({ ...settingsForm, appointment_cancel_hours: Number(e.target.value) })} /></div>
        <label className="form-group full" style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <input type="checkbox" checked={Boolean(settingsForm.require_billing_clearance_for_discharge)} onChange={(e) => setSettingsForm({ ...settingsForm, require_billing_clearance_for_discharge: e.target.checked })} />
          <span>Require full billing clearance before Receptionist discharge</span>
        </label>
        <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Save Hospital Settings</button></div>
      </form>
    </div>
  );
}
