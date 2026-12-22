import React from 'react';
import { Award, BedDouble, Building2, HeartPulse, Users } from 'lucide-react';

function getFacilityShowcase(hospital, establishedYear) {
  return [
    {
      src: '/image/hospital-exterior.jpg',
      tag: `Est. ${establishedYear}`,
      title: 'Hospital Campus',
      description: 'Multi-specialty medical block with dedicated emergency drop-off and outpatient wing.',
      alt: `${hospital.hospital_name} exterior campus`,
    },
    {
      src: '/image/icu-room.jpg',
      tag: '24x7 Critical Care',
      title: 'Modern ICU Rooms',
      description: 'Continuous multiparameter cardiac monitoring, ventilator beds, and isolation support.',
      alt: `${hospital.hospital_name} Intensive Care Unit room`,
    },
    {
      src: '/image/general-ward.jpg',
      tag: 'Hygiene & Comfort',
      title: 'General Wards',
      description: 'Bright, ventilated recovery wards with bedside nurse call consoles and privacy curtains.',
      alt: `${hospital.hospital_name} general patient ward`,
    },
    {
      src: '/image/doctors-team.jpg',
      tag: 'Clinical Excellence',
      title: 'Medical & Doctors Team',
      description: 'Senior consultants, surgeons, and resident specialists collaborating for patient recovery.',
      alt: `${hospital.hospital_name} doctors and clinical team`,
    },
  ];
}

function Milestone({ icon: Icon, label, title, description }) {
  return (
    <div className="about-milestone-tile">
      <span style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 700, display: 'inline-flex', alignItems: 'center', gap: 5 }}>
        <Icon size={13} color="var(--brand-primary)" />
        <span>{label}</span>
      </span>
      <strong style={{ fontSize: 20 }}>{title}</strong>
      <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>{description}</span>
    </div>
  );
}

export function AboutHospitalSection({ hospital, establishedYear, doctorsCount }) {
  const facilities = getFacilityShowcase(hospital, establishedYear);

  return (
    <section id="about-us" className="card about-us-section">
      <div className="about-us-header-grid">
        <div>
          <div className="badge badge-info" style={{ marginBottom: 10 }}>
            <Building2 size={13} />
            <span>About Us &bull; Established {establishedYear}</span>
          </div>
          <h2 className="card-title" style={{ fontSize: 'clamp(20px, 2.4vw, 26px)', marginBottom: 8 }}>
            {hospital.hospital_name}
          </h2>
          <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: 14.5, lineHeight: 1.65 }}>
            {hospital.about_us ||
              `Founded in ${establishedYear}, ${hospital.hospital_name} provides multi-specialty inpatient, critical care ICU, general ward, diagnostic laboratory, and outpatient clinical services.`}
          </p>
        </div>

        <div className="about-milestones">
          <Milestone
            icon={Award}
            label="ESTABLISHED"
            title={establishedYear}
            description={`Serving healthcare since ${establishedYear}`}
          />
          <Milestone
            icon={HeartPulse}
            label="CRITICAL CARE"
            title="24x7 ICU"
            description="Ventilator & monitored beds"
          />
          <Milestone
            icon={BedDouble}
            label="INPATIENT CARE"
            title="General Wards"
            description="Hygienic recovery bays & nursing"
          />
          <Milestone
            icon={Users}
            label="MEDICAL TEAM"
            title={`${doctorsCount || 6}+ Doctors`}
            description="Multi-specialty consultants"
          />
        </div>
      </div>

      <div className="facility-gallery-grid">
        {facilities.map((facility) => (
          <article key={facility.title} className="facility-photo-card">
            <div className="facility-photo-media">
              <img src={facility.src} alt={facility.alt} loading="lazy" />
              <span className="facility-photo-tag">{facility.tag}</span>
            </div>
            <div className="facility-photo-body">
              <strong style={{ fontSize: 15 }}>{facility.title}</strong>
              <p style={{ margin: 0, fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                {facility.description}
              </p>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
