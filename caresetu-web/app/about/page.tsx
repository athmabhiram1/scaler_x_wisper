'use client';

import { useEffect } from 'react';
import Link from 'next/link';

const TEAM = [
  { initials: 'AR', tone: 't1', name: 'Aditi Rao', role: 'Co-founder & CEO' },
  { initials: 'VJ', tone: 't2', name: 'Dr. Vikram Joshi', role: 'Co-founder & Medical Director' },
  { initials: 'SI', tone: 't3', name: 'Sneha Iyer', role: 'Head of Care Team' },
  { initials: 'FA', tone: 't4', name: 'Farhan Ali', role: 'Product & Engineering' },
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

export default function AboutPage() {
  useReveal();

  return (
    <div className="page">
      <div className="page-hero">
        <div className="container">
          <p className="eyebrow">About CareSetu</p>
          <h1 className="h1--sm">Care doesn&apos;t end when you leave the hospital.</h1>
          <p className="lead">That&apos;s the simple idea CareSetu was built on.</p>
        </div>
      </div>

      <section className="section pt0">
        <div className="container story-grid">
          <div className="story-copy reveal">
            <h2 className="h2">Built around one moment — coming home.</h2>
            <p>
              Most people remember the day they left hospital: the discharge papers,
              the bag of medicines, the long list of instructions. And then — quiet.
              Recovery happens at home, often alone, with questions nobody thought to
              answer.
            </p>
            <p>
              CareSetu started in 2023, when our co-founder — a nurse with fifteen
              years on the wards — watched patient after patient return with avoidable
              complications, simply because no one had checked in. A phone call, she
              realised, was all it took. No app to download, no portal to log into.
              Just someone asking how you&apos;re doing.
            </p>
            <p>
              Today, our care team makes thousands of those calls every week, in eight
              languages, for hospitals across the country. The technology is
              deliberately simple. What matters is that a real person listens — and
              that the small, important things don&apos;t slip through.
            </p>
          </div>
          <div className="story-art reveal">
            <svg className="art-svg" viewBox="0 0 560 420" role="img" aria-label="Illustration of a bridge connecting a hospital and a home">
              <ellipse cx="130" cy="340" rx="170" ry="66" fill="#E4EFE8" />
              <ellipse cx="430" cy="340" rx="170" ry="66" fill="#F3E7D4" />
              <g>
                <rect x="70" y="190" width="120" height="118" rx="12" fill="#FFFFFF" stroke="#DCD2BF" strokeWidth="2" />
                <rect x="70" y="190" width="120" height="26" rx="12" fill="#E4EFE8" />
                <rect x="88" y="232" width="20" height="16" rx="4" fill="#E4EFE8" />
                <rect x="152" y="232" width="20" height="16" rx="4" fill="#E4EFE8" />
                <rect x="118" y="272" width="24" height="36" rx="6" fill="#0B4A41" />
                <circle cx="130" cy="176" r="16" fill="#106B5F" />
                <path d="M130 168v16M122 176h16" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
              </g>
              <g>
                <rect x="372" y="232" width="112" height="76" rx="10" fill="#FFFFFF" stroke="#DCD2BF" strokeWidth="2" />
                <path d="M362 236 428 196l66 40Z" fill="#E2A23B" />
                <rect x="386" y="254" width="18" height="16" rx="4" fill="#F3E7D4" />
                <rect x="416" y="262" width="24" height="46" rx="6" fill="#E2A23B" />
              </g>
              <path d="M186 232 C 250 150, 310 150, 374 232" fill="none" stroke="#106B5F" strokeWidth="3.5" strokeLinecap="round" />
              <path d="M196 246 C 254 172, 306 172, 364 246" fill="none" stroke="#B9CDC2" strokeWidth="2.5" strokeDasharray="1 9" strokeLinecap="round" />
              <g className="art-waves" stroke="#E2A23B" fill="none" strokeWidth="3" strokeLinecap="round">
                <path className="w1" d="M268 176a12 12 0 0 1 24 0" />
                <path className="w2" d="M258 172a22 22 0 0 1 44 0" />
                <path className="w3" d="M248 168a32 32 0 0 1 64 0" />
              </g>
              <path className="art-heart" d="M470 160c-6-5.5-11-9.5-11-15a6.5 6.5 0 0 1 11-4.6 6.5 6.5 0 0 1 11 4.6c0 5.5-5 9.5-11 15Z" fill="#D96C4F" />
              <circle cx="70" cy="120" r="4" fill="#E2A23B" />
              <circle cx="500" cy="220" r="4" fill="#106B5F" />
              <circle cx="60" cy="250" r="3" fill="#D96C4F" />
            </svg>
            <p className="art-cap">A bridge — setu — between the hospital and home.</p>
          </div>
        </div>
      </section>

      <section className="band section">
        <div className="container">
          <div className="sec-head reveal">
            <p className="eyebrow">What we believe</p>
            <h2>Three rules we never break.</h2>
          </div>
          <div className="feat-grid feat-grid--3 stagger">
            <div className="feat">
              <div className="feat-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 22s8-3.6 8-10V5.5L12 2 4 5.5V12c0 6.4 8 10 8 10Z" />
                  <path d="m9 11.5 2 2 4-4.5" />
                </svg>
              </div>
              <h3>Private by default</h3>
              <p>
                Your health details are used only for your care. They are never sold,
                never used for advertising, and deleted the moment you ask.
              </p>
            </div>
            <div className="feat">
              <div className="feat-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 11.5a8.5 8.5 0 0 1-12.4 7.5L3 21l2-5.6A8.5 8.5 0 1 1 21 11.5Z" />
                  <path d="M12 13.2s-2.6-1.7-2.6-3.5A1.9 1.9 0 0 1 12 8a1.9 1.9 0 0 1 2.6 1.7c0 1.8-2.6 3.5-2.6 3.5Z" />
                </svg>
              </div>
              <h3>Plain language, always</h3>
              <p>
                No jargon, no medical alphabet soup. If we can&apos;t explain something
                simply, we haven&apos;t done our job yet.
              </p>
            </div>
            <div className="feat">
              <div className="feat-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z" />
                </svg>
              </div>
              <h3>Patients first, always</h3>
              <p>
                Every decision starts with one question: is this easier for the patient?
                If the answer is no, we go back to the drawing board.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="section">
        <div className="container">
          <div className="sec-head center reveal">
            <p className="eyebrow">The team</p>
            <h2>A small team that takes the calls personally.</h2>
          </div>
          <div className="team-grid stagger">
            {TEAM.map((t) => (
              <div className="team-card" key={t.name}>
                <div className={`avatar avatar-lg ${t.tone}`}>{t.initials}</div>
                <h3>{t.name}</h3>
                <p>{t.role}</p>
              </div>
            ))}
          </div>
          <p className="team-note reveal">
            Backed by a care team of 40+ nurses and health workers across the country.
          </p>
        </div>
      </section>

      <section className="section pt0">
        <div className="container">
          <div className="cta-band reveal">
            <div className="cta-inner">
              <div className="cta-text">
                <h2>Come recover with us.</h2>
                <p>Whether you&apos;re a patient, a family member or a hospital — we&apos;d love to talk.</p>
              </div>
              <div className="btn-row" style={{ marginTop: 0 }}>
                <Link className="btn btn-white" href="/book">
                  Book your call
                </Link>
                <Link className="btn btn-outline-light" href="/help">
                  Partner with us
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
