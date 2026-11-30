'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';

const FILTERS = [
  { value: 'all', label: 'All specialties' },
  { value: 'cardiology', label: 'Cardiology' },
  { value: 'orthopaedics', label: 'Orthopaedics' },
  { value: 'general', label: 'General Medicine' },
  { value: 'paediatrics', label: 'Paediatrics' },
  { value: 'gynaecology', label: 'Gynaecology' },
  { value: 'neurology', label: 'Neurology' },
];

const DOCTORS = [
  { spec: 'cardiology', initials: 'AS', tone: 't1', name: 'Dr. Ananya Sharma', title: 'Cardiologist', hosp: 'City Care Hospital', meta: ['14 yrs experience', 'Speaks English & Hindi'] },
  { spec: 'orthopaedics', initials: 'RM', tone: 't2', name: 'Dr. Rohan Mehta', title: 'Orthopaedic Surgeon', hosp: 'Sunrise Multispeciality', meta: ['11 yrs experience', 'English, Hindi & Marathi'] },
  { spec: 'general', initials: 'PN', tone: 't3', name: 'Dr. Priya Nair', title: 'General Physician', hosp: 'Lakeside Clinic', meta: ['9 yrs experience', 'English, Malayalam & Hindi'] },
  { spec: 'paediatrics', initials: 'AP', tone: 't4', name: 'Dr. Arjun Patel', title: 'Paediatrician', hosp: "Little Steps Children's Hospital", meta: ['12 yrs experience', 'English, Gujarati & Hindi'] },
  { spec: 'gynaecology', initials: 'KR', tone: 't2', name: 'Dr. Kavitha Reddy', title: 'Obstetrician & Gynaecologist', hosp: "Rosewood Women's Hospital", meta: ['15 yrs experience', 'English, Telugu & Hindi'] },
  { spec: 'neurology', initials: 'SK', tone: 't1', name: 'Dr. Sameer Khan', title: 'Neurologist', hosp: 'City Care Hospital', meta: ['13 yrs experience', 'English, Urdu & Hindi'] },
];

function useReveal() {
  useEffect(() => {
    const els = Array.from(document.querySelectorAll('.reveal,.stagger'));
    if (!('IntersectionObserver' in window)) {
      els.forEach((el) => el.classList.add('in-view'));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add('in-view');
            io.unobserve(e.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: '0px 0px -6% 0px' }
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);
}

export default function DoctorsPage() {
  useReveal();
  const [filter, setFilter] = useState('all');
  const visible = DOCTORS.filter((d) => filter === 'all' || d.spec === filter);

  return (
    <div className="page">
      <div className="page-hero">
        <div className="container">
          <p className="eyebrow">Our network</p>
          <h1 className="h1--sm">The doctors who&apos;ll look after you.</h1>
          <p className="lead">
            CareSetu works with trusted hospitals and clinics across the city, so
            your follow-up is always with someone who knows your case.
          </p>
        </div>
      </div>

      <section className="section pt0">
        <div className="container">
          <div className="filters reveal">
            {FILTERS.map((f) => (
              <button
                key={f.value}
                className={`fbtn${filter === f.value ? ' active' : ''}`}
                type="button"
                onClick={() => setFilter(f.value)}
              >
                {f.label}
              </button>
            ))}
          </div>
          <div className="doc-grid" id="docGrid" key={filter}>
            {visible.map((d) => (
              <article className="doc" data-spec={d.spec} key={d.name}>
                <div className={`avatar ${d.tone}`}>{d.initials}</div>
                <h3>{d.name}</h3>
                <div className="spec">{d.title}</div>
                <div className="hosp">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M3 21h18M5 21V5a2 2 0 0 1 2-2h7a2 2 0 0 1 2 2v16M16 8h3a1 1 0 0 1 1 1v12M9 7h2m-2 4h2m-2 4h2" />
                  </svg>
                  {d.hosp}
                </div>
                <div className="doc-meta">
                  {d.meta.map((m) => (
                    <span className="chip-sm" key={m}>
                      {m}
                    </span>
                  ))}
                </div>
                <div className="avail">
                  <i></i> Available this week
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="section pt0">
        <div className="container">
          <div className="cta-band reveal">
            <div className="cta-inner">
              <div className="cta-text">
                <h2>Don&apos;t see your hospital?</h2>
                <p>
                  We&apos;re adding new partners every month. Ask your hospital&apos;s
                  front desk about CareSetu, or talk to our team.
                </p>
              </div>
              <Link className="btn btn-white" href="/help">
                Talk to our team{' '}
                <svg className="i i-arr" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M5 12h14M13 6l6 6-6 6" />
                </svg>
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
