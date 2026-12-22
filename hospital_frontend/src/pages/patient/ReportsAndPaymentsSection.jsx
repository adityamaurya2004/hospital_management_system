import React from 'react';
import { CreditCard, Download, FileText, Mail, ShieldCheck } from 'lucide-react';
import { downloadPrivateFile } from '../../services/apiClient';
import { hospitalApi } from '../../services/hmsApi';
import { Badge, Modal, StatCard } from '../../components/CommonUI';
import { extractApiError, formatCurrency, formatDateTime } from '../../utils/formatters';

export function PatientReportsSection({ labReports, records, prescriptions, showToast }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Verified Laboratory Reports</h2>
            <p className="card-subtitle">Private document storage; download PDF or receive directly from the hospital server via email</p>
          </div>
        </div>
        {labReports.length === 0 ? (
          <div className="alert alert-info">No verified lab reports available yet.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Report No</th>
                  <th>Test Name</th>
                  <th>Observed Result</th>
                  <th>Verified On</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {labReports.map((rep) => (
                  <tr key={rep.id}>
                    <td><strong>{rep.report_number}</strong></td>
                    <td>{rep.test_name}</td>
                    <td>
                      {rep.result_value} {rep.unit}{' '}
                      {rep.is_abnormal ? <Badge status="OCCUPIED" label="Abnormal" /> : <Badge status="AVAILABLE" label="Normal" />}
                    </td>
                    <td>{formatDateTime(rep.verified_at)}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => downloadPrivateFile(`/laboratory/reports/${rep.id}/download/`, `${rep.report_number}.pdf`)}
                        >
                          <Download size={14} /> PDF Report
                        </button>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={async () => {
                            try {
                              const res = await hospitalApi.sendLabReportEmail(rep.id, { patient_only: true });
                              showToast(res.data?.detail || `Lab report ${rep.report_number} emailed from server.`);
                            } catch (err) {
                              showToast(extractApiError(err, 'Failed to email lab report.'), 'error');
                            }
                          }}
                        >
                          <Mail size={14} /> Email from Server
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Consultation &amp; Medical Reports</h2>
            <p className="card-subtitle">Download consultation summary PDF or receive it from server via email</p>
          </div>
        </div>
        {records.length === 0 ? (
          <div className="alert alert-info">No consultation medical reports available yet.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Record No</th>
                  <th>Doctor</th>
                  <th>Diagnosis</th>
                  <th>Visit Date</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {records.map((rec) => (
                  <tr key={rec.id}>
                    <td><strong>{rec.record_number}</strong></td>
                    <td>Dr. {rec.doctor_name} ({rec.department_name})</td>
                    <td>{rec.diagnosis}</td>
                    <td>{formatDateTime(rec.visit_date)}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => downloadPrivateFile(`/medical-records/${rec.id}/pdf/`, `${rec.record_number}.pdf`)}
                        >
                          <Download size={14} /> Report PDF
                        </button>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={async () => {
                            try {
                              const res = await hospitalApi.sendMedicalRecordEmail(rec.id);
                              showToast(res.data?.detail || `Medical report ${rec.record_number} emailed from server.`);
                            } catch (err) {
                              showToast(extractApiError(err, 'Failed to email medical report.'), 'error');
                            }
                          }}
                        >
                          <Mail size={14} /> Email from Server
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">My Prescriptions</h2>
        </div>
        {prescriptions.length === 0 ? (
          <div className="alert alert-info">No prescriptions issued yet.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Prescription No</th>
                  <th>Doctor</th>
                  <th>Diagnosis</th>
                  <th>Issued On</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {prescriptions.map((rx) => (
                  <tr key={rx.id}>
                    <td><strong>{rx.prescription_number}</strong></td>
                    <td>Dr. {rx.doctor_name}</td>
                    <td>{rx.diagnosis}</td>
                    <td>{formatDateTime(rx.issued_at)}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => downloadPrivateFile(`/medical-records/prescriptions/${rx.id}/pdf/`, `${rx.prescription_number}.pdf`)}
                        >
                          <Download size={14} /> Prescription PDF
                        </button>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={async () => {
                            try {
                              const res = await hospitalApi.sendPrescriptionEmail(rx.id);
                              showToast(res.data?.detail || `Prescription ${rx.prescription_number} emailed from server.`);
                            } catch (err) {
                              showToast(extractApiError(err, 'Failed to email prescription.'), 'error');
                            }
                          }}
                        >
                          <Mail size={14} /> Email from Server
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export function PatientPaymentsSection({
  hospital,
  invoices,
  payments,
  payingInvoice,
  setPayingInvoice,
  payAmount,
  setPayAmount,
  payingBusy,
  onServerVerifiedOnlinePayment,
  showToast,
}) {
  const totalBilled = invoices.reduce((acc, inv) => acc + Number(inv.total_amount || 0), 0);
  const totalPaidAmt = invoices.reduce((acc, inv) => acc + Number(inv.paid_amount || 0), 0);
  const totalBalance = invoices.reduce((acc, inv) => acc + Number(inv.balance_due || 0), 0);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="stats-grid">
        <StatCard label="Total Billed" value={formatCurrency(totalBilled, hospital.currency_symbol)} icon={FileText} />
        <StatCard label="Total Paid" value={formatCurrency(totalPaidAmt, hospital.currency_symbol)} icon={ShieldCheck} />
        <StatCard label="Balance Due" value={formatCurrency(totalBalance, hospital.currency_symbol)} icon={CreditCard} />
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">My Bills &amp; Invoices</h2>
            <p className="card-subtitle">Download PDF bills, email copies from server, or pay open balances securely online</p>
          </div>
        </div>
        {invoices.length === 0 ? (
          <div className="alert alert-info">No invoices generated yet.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Invoice No</th>
                  <th>Type &amp; Items</th>
                  <th>Total</th>
                  <th>Paid</th>
                  <th>Balance Due</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {invoices.map((inv) => (
                  <tr key={inv.id}>
                    <td><strong>{inv.invoice_number}</strong></td>
                    <td>
                      <div><strong>{inv.bill_type}</strong></div>
                      {inv.items?.length ? (
                        <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                          {inv.items.map((it) => it.description).slice(0, 2).join(', ')}
                          {inv.items.length > 2 ? ` (+${inv.items.length - 2} more)` : ''}
                        </div>
                      ) : null}
                    </td>
                    <td>{formatCurrency(inv.total_amount, hospital.currency_symbol)}</td>
                    <td>{formatCurrency(inv.paid_amount, hospital.currency_symbol)}</td>
                    <td><strong>{formatCurrency(inv.balance_due, hospital.currency_symbol)}</strong></td>
                    <td><Badge status={inv.status} /></td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => downloadPrivateFile(`/billing/invoices/${inv.id}/pdf/`, `${inv.invoice_number}.pdf`)}
                        >
                          <Download size={14} /> Invoice PDF
                        </button>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={async () => {
                            try {
                              const res = await hospitalApi.sendInvoiceEmail(inv.id);
                              showToast(res.data?.detail || `Bill ${inv.invoice_number} emailed from server.`);
                            } catch (err) {
                              showToast(extractApiError(err, 'Failed to email bill.'), 'error');
                            }
                          }}
                        >
                          <Mail size={14} /> Email Bill
                        </button>
                        {Number(inv.balance_due) > 0 ? (
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => {
                              setPayingInvoice(inv);
                              setPayAmount(String(inv.balance_due));
                            }}
                          >
                            Pay Online
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Payment History &amp; Receipts</h2>
        </div>
        {payments.length === 0 ? (
          <div className="alert alert-info">No payment transactions recorded yet.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Transaction ID</th>
                  <th>Invoice No</th>
                  <th>Amount</th>
                  <th>Method</th>
                  <th>Status</th>
                  <th>Date</th>
                  <th>Receipt</th>
                </tr>
              </thead>
              <tbody>
                {payments.map((p) => (
                  <tr key={p.id}>
                    <td><strong>{p.transaction_id}</strong></td>
                    <td>{p.invoice_number}</td>
                    <td>{formatCurrency(p.amount, hospital.currency_symbol)}</td>
                    <td>{p.payment_method}</td>
                    <td><Badge status={p.status} /></td>
                    <td>{formatDateTime(p.payment_date)}</td>
                    <td>
                      {p.receipt ? (
                        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                          <button
                            type="button"
                            className="btn btn-outline btn-sm"
                            onClick={() => downloadPrivateFile(`/billing/payments/${p.id}/receipt-pdf/`, `${p.receipt.receipt_number}.pdf`)}
                          >
                            <Download size={14} /> {p.receipt.receipt_number}
                          </button>
                          <button
                            type="button"
                            className="btn btn-outline btn-sm"
                            onClick={async () => {
                              try {
                                const res = await hospitalApi.sendPaymentReceiptEmail(p.id);
                                showToast(res.data?.detail || `Receipt ${p.receipt.receipt_number} emailed from server.`);
                              } catch (err) {
                                showToast(extractApiError(err, 'Failed to email payment receipt.'), 'error');
                              }
                            }}
                          >
                            <Mail size={14} /> Email Receipt
                          </button>
                        </div>
                      ) : '-'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal open={Boolean(payingInvoice)} title="Secure Online Payment" onClose={() => setPayingInvoice(null)}>
        {payingInvoice ? (
          <form onSubmit={onServerVerifiedOnlinePayment} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="alert alert-info">
              <ShieldCheck size={18} style={{ flexShrink: 0 }} />
              <span>
                Online payments are verified cryptographically on the backend before your invoice is marked paid.
              </span>
            </div>
            <div className="form-group">
              <label className="form-label">Invoice</label>
              <input className="input" readOnly value={`${payingInvoice.invoice_number} (Balance: ${payingInvoice.balance_due})`} />
            </div>
            <div className="form-group">
              <label className="form-label">Amount ({hospital.currency_symbol})</label>
              <input
                type="number"
                step="0.01"
                min="1"
                max={payingInvoice.balance_due}
                className="input"
                required
                value={payAmount}
                onChange={(e) => setPayAmount(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={payingBusy}>
              {payingBusy ? 'Verifying via Payment Gateway...' : 'Proceed & Verify Payment'}
            </button>
          </form>
        ) : null}
      </Modal>
    </div>
  );
}
