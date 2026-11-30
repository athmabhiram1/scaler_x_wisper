'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';

const CAPTIONS = [
  "Hi Meera! This is CareSetu — we'd like to check how your recovery is going.",
  'Are you able to take your medicines on time?',
  "Wonderful. I've set a reminder call for 2 PM every day.",
  'Shall I book your follow-up with Dr. Sharma for Friday at 11 AM?',
  "All done! You'll get an SMS with the details. Take care, Meera!",
];

const STATS = [
  { target: 38000, suffix: '+', decimals: 0, label: 'follow-up calls completed' },
  { target: 92, suffix: '%', decimals: 0, label: 'of patients feel more confident about recovery' },
  { target: 11500, suffix: '+', decimals: 0, label: 'follow-up appointments booked' },
  { target: 4.8, suffix: '/5', decimals: 1, label: 'average patient rating' },
];

const TESTIMONIALS = [
  {
    quote:
      'I live alone after my knee surgery. That call every morning felt like a family member checking in on me.',
    name: 'Ramesh K. — Pune',
  },
  {
    quote:
      "My mother doesn't use apps or portals. A simple phone call she understands — that's what real care looks like.",
    name: 'Anita S. — Delhi',
  },
  {
    quote:
      "The reminder call saved me. I'd forgotten my evening dose twice that week — I hadn't even noticed.",
    name: 'Meera J. — Bengaluru',
  },
];

const HOSPITALS = [
  'City Care Hospital',
  'Sunrise Multispeciality',
  'Lakeside Clinic',
  "Rosewood Women's Hospital",
  "Little Steps Children's Hospital",
  'Ashoka Health Network',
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

function formatStat(value: number, decimals: number) {
  return decimals > 0 ? value.toFixed(decimals) : Math.round(value).toLocaleString('en-IN');
}

function Stat({ target, suffix, decimals, label }: { target: number; suffix: string; decimals: number; label: string }) {
  const [display, setDisplay] = useState(formatStat(0, decimals));
  useEffect(() => {
    let raf = 0;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const dur = reduced ? 0 : 1500;
    let t0: number | null = null;
    const frame = (t: number) => {
      if (t0 === null) t0 = t;
      const p = dur ? Math.min(1, (t - t0) / dur) : 1;
      const eased = 1 - Math.pow(1 - p, 3);
      setDisplay(formatStat(target * eased, decimals) + (p === 1 ? suffix : ''));
      if (p < 1) raf = requestAnimationFrame(frame);
    };
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            raf = requestAnimationFrame(frame);
            io.disconnect();
          }
        });
      },
      { threshold: 0.5 }
    );
    const el = document.getElementById(`stat-${label}`);
    if (el) io.observe(el);
    return () => {
      io.disconnect();
      cancelAnimationFrame(raf);
    };
  }, [target, suffix, decimals, label]);
  return (
    <div className="stat" id={`stat-${label}`}>
      <div className="stat-num">{display}</div>
      <div className="stat-label">{label}</div>
    </div>
  );
}

function CheckIcon({ className = 'i' }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M20 6 9 17l-5-5" />
    </svg>
  );
}

function ArrowIcon() {
  return (
    <svg className="i i-arr" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M5 12h14M13 6l6 6-6 6" />
    </svg>
  );
}

export default function HomePage() {
  useReveal();
  const [caption, setCaption] = useState(CAPTIONS[0]);
  const [swapping, setSwapping] = useState(false);
  const [secs, setSecs] = useState(2);
  const [tIndex, setTIndex] = useState(0);

  // Hero: rotating captions.
  useEffect(() => {
    let idx = 0;
    const id = window.setInterval(() => {
      setSwapping(true);
      window.setTimeout(() => {
        idx = (idx + 1) % CAPTIONS.length;
        setCaption(CAPTIONS[idx]);
        setSwapping(false);
      }, 360);
    }, 4200);
    return () => window.clearInterval(id);
  }, []);

  // Hero: call timer.
  useEffect(() => {
    const id = window.setInterval(() => setSecs((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, []);

  // Testimonial rotator.
  useEffect(() => {
    const id = window.setInterval(
      () => setTIndex((i) => (i + 1) % TESTIMONIALS.length),
      6000
    );
    return () => window.clearInterval(id);
  }, []);

  const mm = String(Math.floor(secs / 60)).padStart(2, '0');
  const ss = String(secs % 60).padStart(2, '0');

  return (
    <div className="page">
      {/* Hero */}
      <div className="hero">
        <div className="container hero-grid">
          <div className="hero-copy">
            <p className="eyebrow">Free follow-up calls after discharge</p>
            <h1 className="h1">
              Home from the hospital?{' '}
              <span className="hl">
                We&apos;ll call
                <svg viewBox="0 0 120 12" preserveAspectRatio="none" aria-hidden="true">
                  <path d="M3 9C25 4 55 3 80 6S112 9 117 5" pathLength="100" />
                </svg>
              </span>{' '}
              to see how you&apos;re doing.
            </h1>
            <p className="lead">
              CareSetu phones every patient a day or two after discharge — reminding
              you about medicines, booking your follow-up visit, and answering
              questions in plain language. No app, no login, nothing to pay.
            </p>
            <div className="btn-row">
              <Link className="btn btn-primary" href="/book">
                Book your call <ArrowIcon />
              </Link>
              <Link className="btn btn-ghost" href="/how-it-works">
                See how it works
              </Link>
            </div>
            <div className="hero-meta">
              <span>
                <CheckIcon /> Free for patients
              </span>
              <span>
                <CheckIcon /> Works on any phone
              </span>
              <span>
                <CheckIcon /> Calls in 8 languages
              </span>
            </div>
          </div>
          <div className="hero-visual" aria-hidden="true">
            <div className="hero-stage">
              <div className="blob"></div>
              <div className="dotgrid"></div>
              <div className="chip-float chip-a">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="m10.5 20.5-7-7a4.95 4.95 0 1 1 7-7l7 7a4.95 4.95 0 1 1-7 7Z" />
                  <path d="m8.5 8.5 7 7" />
                </svg>
                Medicine reminder set · 9 AM
              </div>
              <div className="chip-float chip-b">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="4" width="18" height="17" rx="2" />
                  <path d="M8 2v4M16 2v4M3 10h18" />
                  <path d="m9 15.5 2 2 4-4" />
                </svg>
                Follow-up booked · Fri 11 AM
              </div>
              <div className="phone">
                <div className="phone-notch"></div>
                <div className="phone-screen">
                  <div className="caller">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
                      <path d="M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4" />
                    </svg>
                  </div>
                  <div className="caller-name">CareSetu Care Team</div>
                  <div className="caller-sub">Incoming follow-up call</div>
                  <div className="eq">
                    <span></span>
                    <span></span>
                    <span></span>
                    <span></span>
                    <span></span>
                    <span></span>
                  </div>
                  <div className="call-timer">
                    {mm}:{ss}
                  </div>
                  <div className={`hero-caption${swapping ? ' swap' : ''}`}>{caption}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Hospital marquee */}
      <div className="marquee" aria-hidden="true">
        <div className="marquee-track">
          {[0, 1].map((group) => (
            <div className="mq-group" key={group}>
              {HOSPITALS.map((h) => (
                <span className="mq-item" key={h}>
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
                    <path d="M12 5v14M5 12h14" />
                  </svg>
                  {h}
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>

      {/* Stats */}
      <section className="stats">
        <div className="container stats-grid reveal">
          {STATS.map((s) => (
            <Stat key={s.label} {...s} />
          ))}
        </div>
      </section>

      {/* How it works preview */}
      <section className="section">
        <div className="container">
          <div className="sec-head reveal">
            <p className="eyebrow">How it works</p>
            <h2>Three steps between the hospital door and feeling looked after.</h2>
          </div>
          <div className="steps stagger">
            <div className="step">
              <div className="step-num">1</div>
              <h3>You leave hospital</h3>
              <p>
                Your hospital shares a few basic details with us — your name,
                discharge date and doctor. Nothing more, nothing private.
              </p>
            </div>
            <div className="step">
              <div className="step-num">2</div>
              <h3>We call you</h3>
              <p>
                Within 48 hours, at a time you picked, a friendly voice asks how
                your recovery is going. That&apos;s it.
              </p>
            </div>
            <div className="step">
              <div className="step-num">3</div>
              <h3>You&apos;re all sorted</h3>
              <p>
                Reminders set, follow-up booked, questions answered — and every
                detail confirmed by SMS.
              </p>
            </div>
          </div>
          <div className="center reveal">
            <Link className="link-arrow" href="/how-it-works">
              See a full walkthrough{' '}
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M5 12h14M13 6l6 6-6 6" />
              </svg>
            </Link>
          </div>
        </div>
      </section>

      {/* What we help with */}
      <section className="band section">
        <div className="container">
          <div className="sec-head reveal">
            <p className="eyebrow">What we help with</p>
            <h2>One friendly call that takes care of the small, important things.</h2>
          </div>
          <div className="feat-grid stagger">
            <div className="feat">
              <div className="feat-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="m10.5 20.5-7-7a4.95 4.95 0 1 1 7-7l7 7a4.95 4.95 0 1 1-7 7Z" />
                  <path d="m8.5 8.5 7 7" />
                </svg>
              </div>
              <h3>Medicine reminders</h3>
              <p>A gentle call at the right times, so doses aren&apos;t missed while you&apos;re getting better.</p>
            </div>
            <div className="feat">
              <div className="feat-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="4" width="18" height="17" rx="2" />
                  <path d="M8 2v4M16 2v4M3 10h18" />
                  <path d="m9 15.5 2 2 4-4" />
                </svg>
              </div>
              <h3>Follow-up bookings</h3>
              <p>We fix the appointment with your doctor and send the date, time and address by SMS.</p>
            </div>
            <div className="feat">
              <div className="feat-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 11.5a8.5 8.5 0 0 1-12.4 7.5L3 21l2-5.6A8.5 8.5 0 1 1 21 11.5Z" />
                  <path d="M12 13.2s-2.6-1.7-2.6-3.5A1.9 1.9 0 0 1 12 8a1.9 1.9 0 0 1 2.6 1.7c0 1.8-2.6 3.5-2.6 3.5Z" />
                </svg>
              </div>
              <h3>Recovery check-ins</h3>
              <p>Simple questions about sleep, food and pain — flagged to your care team if something seems off.</p>
            </div>
            <div className="feat">
              <div className="feat-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                  <circle cx="9" cy="7" r="4" />
                  <path d="M22 21v-2a4 4 0 0 0-3-3.87M15 3.13a4 4 0 0 1 0 7.75" />
                </svg>
              </div>
              <h3>Family updates</h3>
              <p>Add a family member to the call, wherever they live, so everyone knows you&apos;re on track.</p>
            </div>
          </div>
        </div>
      </section>

      {/* Testimonials */}
      <section className="section">
        <div className="container tst reveal">
          <div className="tst-ico" aria-hidden="true">
            &ldquo;
          </div>
          <div className="tst-slides">
            {TESTIMONIALS.map((t, i) => (
              <figure className={`tst-slide${i === tIndex ? ' active' : ''}`} key={t.name}>
                <blockquote className="tst-quote">{t.quote}</blockquote>
                <figcaption className="tst-name">{t.name}</figcaption>
              </figure>
            ))}
          </div>
          <div className="tst-dots">
            {TESTIMONIALS.map((t, i) => (
              <button
                key={t.name}
                type="button"
                className={`tdot${i === tIndex ? ' active' : ''}`}
                aria-label={`Testimonial ${i + 1}`}
                onClick={() => setTIndex(i)}
              ></button>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="section pt0">
        <div className="container">
          <div className="cta-band reveal">
            <div className="cta-inner">
              <div className="cta-text">
                <h2>Leaving the hospital soon?</h2>
                <p>
                  Tell us when you&apos;re free and we&apos;ll take it from there —
                  the call, the reminders, the appointment.
                </p>
              </div>
              <Link className="btn btn-white" href="/book">
                Book your call <ArrowIcon />
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
