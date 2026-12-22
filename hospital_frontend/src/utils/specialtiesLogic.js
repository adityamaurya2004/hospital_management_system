export function classifyDoctorSpecialty(specialization = '', departmentName = '') {
  const text = `${specialization} ${departmentName}`.toLowerCase();

  if (/(dent|tooth|teeth|oral|orthodont|endodont|periodont)/.test(text)) {
    return { key: 'DENTIST', label: 'Dental / Teeth', bg: '#ecfeff', color: '#0e7490' };
  }
  if (/(neuro|brain|nerve|stroke|epilepsy)/.test(text)) {
    return { key: 'NEUROLOGIST', label: 'Neurology / Brain', bg: '#f3e8ff', color: '#7e22ce' };
  }
  if (/(ortho|bone|bones|joint|fracture|musculoskelet|spine)/.test(text)) {
    return { key: 'ORTHOPEDIC', label: 'Orthopedics / Bones', bg: '#fef3c7', color: '#b45309' };
  }
  if (/(cardio|heart|coronary|vascular)/.test(text)) {
    return { key: 'CARDIOLOGY', label: 'Cardiology / Heart', bg: '#ffe4e6', color: '#be123c' };
  }
  if (/(pediat|paediat|child|neonat)/.test(text)) {
    return { key: 'PEDIATRICS', label: 'Pediatrics', bg: '#e0f2fe', color: '#0369a1' };
  }
  if (/(ophthalm|eye|vision|retina)/.test(text)) {
    return { key: 'OPHTHALMOLOGY', label: 'Ophthalmology / Eye', bg: '#eef2ff', color: '#4338ca' };
  }
  if (/(ent|ear|nose|throat|otolar)/.test(text)) {
    return { key: 'ENT', label: 'ENT', bg: '#fef9c3', color: '#a16207' };
  }
  if (/(dermat|skin|cosmet)/.test(text)) {
    return { key: 'DERMATOLOGY', label: 'Dermatology', bg: '#fce7f3', color: '#be185d' };
  }
  if (/(pulmon|lung|respirat|chest)/.test(text)) {
    return { key: 'PULMONOLOGY', label: 'Pulmonology', bg: '#dcfce7', color: '#15803d' };
  }
  if (/(patholog|microbio|diagnos|lab)/.test(text)) {
    return { key: 'PATHOLOGY', label: 'Pathology', bg: '#f1f5f9', color: '#334155' };
  }
  if (/(surg|laparoscop|trauma)/.test(text)) {
    return { key: 'SURGERY', label: 'Surgery', bg: '#fee2e2', color: '#b91c1c' };
  }
  if (/(physician|medicine|internal|general)/.test(text)) {
    return { key: 'GENERAL_MEDICINE', label: 'General Medicine', bg: '#ccfbf1', color: '#0f766e' };
  }
  return { key: 'SPECIALIST', label: departmentName || 'Medical Specialist', bg: '#ccfbf1', color: '#0f766e' };
}
