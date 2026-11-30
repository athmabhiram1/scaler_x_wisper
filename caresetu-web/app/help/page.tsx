'use client';

import { useEffect, useState } from 'react';

const FAQS = [
  {
    q: 'Is CareSetu really free?',
    a: 'Yes. Hospitals partner with us and pay for the service, so it costs patients nothing — no call charges, no subscription, no one-time fee. If anyone asks you to pay for a CareSetu call, please tell us immediately.',
  },
  {
    q: 'Do I need a smartphone or an app?',
    a: 'No. CareSetu works on any phone that can make and receive calls — including basic handsets. There is no app to install and nothing to log into. Everything happens over a normal phone call, confirmed by SMS.',
  },
  {
    q: 'Who will call me, and from which number?',
    a: "You'll be called by our trained care team from 1800 102 4356 — a toll-free number you can save and verify. Our team members identify themselves by name at the start of every call, and they will never ask for bank details, OTPs or payments.",
  },
  {
    q: 'What if I miss the call?',
    a: 'Nothing to worry about. We retry the next day in your preferred time slot, and you can call us back any time on 1800 102 4356 to reschedule. Missed calls never affect your service.',
  },
  {
    q: 'Can a family member take the call for me?',
    a: 'Yes. You can add up to two family members to your CareSetu profile — they can receive the call on your behalf, join a three-way conversation, or simply get updates. Set this up when you book your call, or tell us on the phone.',
  },
  {
    q: 'What languages are the calls in?',
    a: 'Currently eight: English, Hindi, Tamil, Telugu, Marathi, Bengali, Kannada and Malayalam. You choose your language when booking, and you can change it any time on the call itself.',
  },
  {
    q: 'Is my health information safe?',
    a: 'Yes. We only receive the basics needed for your follow-up — name, discharge date, doctor and medicines — directly from your hospital. That information goes to your care team and no one else. We never sell data or use it for advertising, and we delete it on request.',
  },
  {
    q: 'How do I pause or stop the calls?',
    a: 'Just say "stop calls" during any call, or message us on 1800 102 4356. We\'ll pause immediately and confirm by SMS. You can restart whenever you like — it takes one call.',
  },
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

export default function HelpPage() {
  useReveal();
  const [open, setOpen] = useState<number | null>(null);

  return (
    <div className="page">
      <div className="page-hero">
        <div className="container">
          <p className="eyebrow">Help centre</p>
          <h1 className="h1--sm">Questions? We&apos;ve got answers.</h1>
          <p className="lead">
            Everything patients and families usually ask us. Still stuck? We&apos;re
            one call away.
          </p>
        </div>
      </div>

      <section className="section pt0">
        <div className="container">
          <div className="faq-wrap reveal">
            {FAQS.map((f, i) => {
              const isOpen = open === i;
              return (
                <div className={`faq${isOpen ? ' open' : ''}`} key={f.q}>
                  <button
                    className="faq-q"
                    type="button"
                    aria-expanded={isOpen ? 'true' : 'false'}
                    onClick={() => setOpen(isOpen ? null : i)}
                  >
                    {f.q}
                    <span className="fx">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
                        <path d="M12 5v14M5 12h14" />
                      </svg>
                    </span>
                  </button>
                  <div className="faq-a">
                    <div>
                      <p>{f.a}</p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <section className="section pt0">
        <div className="container">
          <div className="sec-head center reveal">
            <p className="eyebrow">Contact</p>
            <h2>Talk to a human.</h2>
            <p className="lead">Our care team answers Mon–Sat, 9 AM – 7 PM.</p>
          </div>
          <div className="contact-grid stagger">
            <div className="con-card">
              <div className="con-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6A19.79 19.79 0 0 1 2.12 4.18 2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92Z" />
                </svg>
              </div>
              <h3>Call us, toll-free</h3>
              <p>For bookings, changes or anything at all.</p>
              <strong>1800 102 4356</strong>
            </div>
            <div className="con-card">
              <div className="con-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 11.5a8.5 8.5 0 0 1-12.4 7.5L3 21l2-5.6A8.5 8.5 0 1 1 21 11.5Z" />
                </svg>
              </div>
              <h3>WhatsApp us</h3>
              <p>Message any time — we reply within a few working hours.</p>
              <strong>+91 98450 12345</strong>
            </div>
            <div className="con-card">
              <div className="con-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="5" width="18" height="14" rx="2" />
                  <path d="m3 7 9 6 9-6" />
                </svg>
              </div>
              <h3>Email</h3>
              <p>For hospitals, partners and detailed queries.</p>
              <strong>care@caresetu.health</strong>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
