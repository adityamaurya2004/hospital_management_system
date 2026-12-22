import React, { useCallback, useEffect, useState } from 'react';
import { Activity, Download, FlaskConical, Mail } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { downloadPrivateFile } from '../../services/apiClient';
import { hospitalApi } from '../../services/hmsApi';
import { Badge, EmployeeGreetingBanner, Modal, StatCard } from '../../components/CommonUI';
import { extractApiError, formatCurrency } from '../../utils/formatters';

export function LabTechPortal({ activeTab }) {
  const { user, hospital } = useAuth();
  const { showToast } = useToast();
  const [dash, setDash] = useState({ summary: {} });
  const [requests, setRequests] = useState([]);
  const [tests, setTests] = useState([]);
  const [recordingReq, setRecordingReq] = useState(null);
  const [resultForm, setResultForm] = useState({
    result_value: '',
    reference_range: '',
    result_notes: '',
    is_abnormal: false,
    file: null,
  });
  const [testForm, setTestForm] = useState({
    test_code: '',
    name: '',
    category: 'Pathology',
    sample_type: 'Blood',
    normal_range: '',
    unit: '',
    price: '500.00',
  });

  const loadAll = useCallback(async () => {
    const [dRes, rRes, tRes] = await Promise.all([
      hospitalApi.getDashboard(),
      hospitalApi.listLabRequests(),
      hospitalApi.listLabTests(),
    ]);
    setDash(dRes.data);
    setRequests(rRes.data.results || rRes.data || []);
    setTests(tRes.data.results || tRes.data || []);
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const submitLabResult = async (verifyAndSend) => {
    if (!recordingReq) return;
    if (!String(resultForm.result_value || '').trim()) {
      showToast('Observed Value is required.', 'error');
      return;
    }
    const fd = new FormData();
    fd.append('result_value', resultForm.result_value);
    fd.append('reference_range', resultForm.reference_range);
    fd.append('result_notes', resultForm.result_notes);
    fd.append('is_abnormal', String(resultForm.is_abnormal));
    fd.append('verify_and_send', String(verifyAndSend));
    if (resultForm.file) fd.append('uploaded_file', resultForm.file);
    try {
      await hospitalApi.recordLabResult(recordingReq.id, fd);
      showToast(
        verifyAndSend
          ? 'Lab report filled, verified, and emailed to both Patient & Doctor!'
          : 'Test result draft recorded and PDF generated.'
      );
      setRecordingReq(null);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleRecordResult = async (e) => {
    e.preventDefault();
    await submitLabResult(true);
  };

  if (activeTab === 'dashboard') {
    const s = dash.summary || {};
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <EmployeeGreetingBanner
          user={user}
          departmentName="Pathology & Diagnostics Laboratory"
          badgeLabel="Laboratory Services"
          subtitle="Track sample collection, enter verified test results, and dispatch authenticated PDF lab reports to doctor and patient emails."
        />
        <div className="stats-grid">
          <StatCard label="New Requests" value={s.requested ?? 0} icon={FlaskConical} />
          <StatCard label="In Progress" value={s.in_progress ?? 0} icon={Activity} />
          <StatCard label="Awaiting Verification" value={s.awaiting_verification ?? 0} icon={Activity} />
          <StatCard label="Verified Today" value={s.verified_today ?? 0} icon={FlaskConical} />
        </div>
      </div>
    );
  }

  if (activeTab === 'catalog') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div className="card">
          <div className="card-header"><h2 className="card-title">Add Laboratory Test</h2></div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await hospitalApi.createLabTest(testForm);
                showToast('Test added to catalog.');
                setTestForm({
                  test_code: '',
                  name: '',
                  category: 'Pathology',
                  sample_type: 'Blood',
                  normal_range: '',
                  unit: '',
                  price: '500.00',
                });
                loadAll();
              } catch (err) {
                showToast(extractApiError(err), 'error');
              }
            }}
            className="form-grid"
          >
            <div className="form-group"><label className="form-label">Code *</label><input className="input" required value={testForm.test_code} onChange={(e) => setTestForm({ ...testForm, test_code: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Name *</label><input className="input" required value={testForm.name} onChange={(e) => setTestForm({ ...testForm, name: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Sample Type</label><input className="input" value={testForm.sample_type} onChange={(e) => setTestForm({ ...testForm, sample_type: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Price ({hospital.currency_symbol})</label><input type="number" step="0.01" className="input" required value={testForm.price} onChange={(e) => setTestForm({ ...testForm, price: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Normal Range</label><input className="input" value={testForm.normal_range} onChange={(e) => setTestForm({ ...testForm, normal_range: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Unit</label><input className="input" value={testForm.unit} onChange={(e) => setTestForm({ ...testForm, unit: e.target.value })} /></div>
            <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Save Test</button></div>
          </form>
        </div>

        <div className="card">
          <div className="card-header"><h2 className="card-title">Laboratory Test Catalog</h2></div>
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Code</th><th>Name</th><th>Sample</th><th>Normal Range</th><th>Price</th></tr></thead>
              <tbody>
                {tests.map((t) => (
                  <tr key={t.id}>
                    <td><strong>{t.test_code}</strong></td><td>{t.name}</td><td>{t.sample_type}</td>
                    <td>{t.normal_range} {t.unit}</td><td>{formatCurrency(t.price, hospital.currency_symbol)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="card">
      <div className="card-header"><h2 className="card-title">Laboratory Queue &amp; Report Verification</h2></div>
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>Req No</th><th>Patient (UHID &amp; Mail)</th><th>Doctor &amp; Emp ID</th><th>Test</th><th>Priority</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            {requests.map((r) => (
              <tr key={r.id}>
                <td><strong>{r.request_number}</strong></td>
                <td>
                  <div><strong>{r.patient_name}</strong> ({r.patient_uhid})</div>
                  <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{r.patient_email}</div>
                </td>
                <td>
                  <div>Dr. {r.doctor_name} (<strong>{r.doctor_employee_id || '-'}</strong>)</div>
                  <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{r.doctor_email}</div>
                </td>
                <td>{r.test_name}</td>
                <td><Badge status={r.priority === 'STAT' ? 'OCCUPIED' : 'ACTIVE'} label={r.priority} /></td>
                <td><Badge status={r.status} /></td>
                <td>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {r.status === 'REQUESTED' ? (
                      <button type="button" className="btn btn-outline btn-sm" onClick={async () => { await hospitalApi.updateLabStatus(r.id, 'SAMPLE_COLLECTED'); loadAll(); }}>
                        Collect Sample
                      </button>
                    ) : null}
                    {['REQUESTED', 'SAMPLE_COLLECTED', 'IN_PROGRESS'].includes(r.status) ? (
                      <button type="button" className="btn btn-primary btn-sm" onClick={() => { setRecordingReq(r); setResultForm({ result_value: '', reference_range: '', result_notes: '', is_abnormal: false, file: null }); }}>
                        Fill &amp; Send Report
                      </button>
                    ) : null}
                    {r.status === 'RESULT_RECORDED' && r.report ? (
                      <button type="button" className="btn btn-secondary btn-sm" onClick={async () => {
                        try {
                          const res = await hospitalApi.verifyLabReport(r.report.id);
                          showToast(res.data?.patient_email_sent ? 'Verified & sent to Patient + Doctor email!' : 'Verified (SMTP email error, try Send Report Email).', res.data?.patient_email_sent ? 'success' : 'error');
                          loadAll();
                        } catch (err) {
                          showToast(extractApiError(err, 'Verification failed.'), 'error');
                        }
                      }}>
                        Verify &amp; Send Emails
                      </button>
                    ) : null}
                    {r.status === 'VERIFIED' && r.report ? (
                      <>
                        <button type="button" className="btn btn-outline btn-sm" onClick={() => downloadPrivateFile(`/laboratory/reports/${r.report.id}/download/`, `${r.report.report_number}.pdf`)}>
                          <Download size={14} /> PDF
                        </button>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={async () => {
                            try {
                              const res = await hospitalApi.sendLabReportEmail(r.report.id);
                              showToast(res.data?.detail || 'Lab report sent from server!');
                            } catch (err) {
                              showToast(extractApiError(err, 'Server email dispatch failed.'), 'error');
                            }
                          }}
                        >
                          <Mail size={14} /> Send Report (Server)
                        </button>
                      </>
                    ) : null}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={Boolean(recordingReq)} title="Fill & Send Laboratory Report" onClose={() => setRecordingReq(null)}>
        <form onSubmit={handleRecordResult} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {recordingReq ? (
            <div className="alert alert-info" style={{ flexDirection: 'column', gap: 4 }}>
              <div>
                <strong>Patient:</strong> {recordingReq.patient_name} ({recordingReq.patient_uhid}) &bull; {recordingReq.patient_email}
              </div>
              <div>
                <strong>Requesting Doctor:</strong> Dr. {recordingReq.doctor_name} (Emp ID: <strong>{recordingReq.doctor_employee_id || '-'}</strong>) &bull; {recordingReq.doctor_email}
              </div>
            </div>
          ) : null}
          <div className="form-group">
            <label className="form-label">Observed Value *</label>
            <input className="input" required value={resultForm.result_value} onChange={(e) => setResultForm({ ...resultForm, result_value: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Reference Range</label>
            <input className="input" value={resultForm.reference_range} onChange={(e) => setResultForm({ ...resultForm, reference_range: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Notes</label>
            <textarea className="textarea" value={resultForm.result_notes} onChange={(e) => setResultForm({ ...resultForm, result_notes: e.target.value })} />
          </div>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 14 }}>
            <input type="checkbox" checked={resultForm.is_abnormal} onChange={(e) => setResultForm({ ...resultForm, is_abnormal: e.target.checked })} />
            Flag as Abnormal Result
          </label>
          <div className="form-group">
            <label className="form-label">Upload Instrument Report (PDF/PNG/JPG, max 5MB)</label>
            <input type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={(e) => setResultForm({ ...resultForm, file: e.target.files?.[0] || null })} />
          </div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button type="submit" className="btn btn-primary" style={{ flex: 1 }}>
              Save &amp; Send to Patient + Doctor
            </button>
            <button type="button" className="btn btn-outline" onClick={() => submitLabResult(false)}>
              Save Draft Only
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
