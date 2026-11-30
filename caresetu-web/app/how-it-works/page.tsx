'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';

type DemoMsg = { w: 'cg' | 'p'; t: string };

const DEMO: DemoMsg[] = [
  { w: 'cg', t: 'Hello! Am I speaking with Meera?' },
  { w: 'p', t: 'Yes, speaking.' },
  { w: 'cg', t: 'Great! This is CareSetu — you left City Care Hospital on Monday. How are you feeling today?' },
  { w: 'p', t: 'Much better, thank you.' },
  { w: 'cg', t: 'Glad to hear it. Are you managing your medicines on time?' },
  { w: 'p', t: 'Mostly… I keep missing the afternoon dose.' },
  { w: 'cg', t: "No problem — I've set a daily reminder call for 2 PM. Shall I also book your follow-up with Dr. Sharma?" },
  { w: 'p', t: 'Yes, please.' },
  { w: 'cg', t: "Done! You're confirmed for Friday at 11 AM. You'll get an SMS with all the details." },
  { w: 'p', t: 'Thank you so much!' },
  { w: 'cg', t: "Take care, Meera. We'll call again tomorrow." },
];

const ASKS = [
  'Medicines — taken on time today?',
  'Pain or discomfort anywhere?',
  'Sleep and appetite this week',
  'Getting around, wound care',
  'Any new symptoms since discharge',
  'Anything you want to ask your doctor',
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

function CheckIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 6 9 17l-5-5" />
    </svg>
  );
}

export default function HowItWorksPage() {
  useReveal();
  const [messages, setMessages] = useState<DemoMsg[]>([]);
  const [typing, setTyping] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [done, setDone] = useState(false);
  const [progress, setProgress] = useState(0);
  const timers = useRef<number[]>([]);
  const chatRef = useRef<HTMLDivElement>(null);

  const later = (fn: () => void, ms: number) => {
    timers.current.push(window.setTimeout(fn, ms));
  };
  const clearAll = () => {
    timers.current.forEach((t) => window.clearTimeout(t));
    timers.current = [];
  };

  useEffect(() => {
    const el = chatRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, typing]);

  useEffect(() => clearAll, []);

  const reset = () => {
    clearAll();
    setMessages([]);
    setTyping(false);
    setProgress(0);
    setDone(false);
  };

  const finish = () => {
    setTyping(false);
    setDone(true);
    setPlaying(false);
  };

  const playAll = (instant: boolean) => {
    if (playing && !instant) return;
    reset();
    setPlaying(true);
    const reduced =
      instant || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced) {
      setMessages(DEMO);
      setProgress(100);
      finish();
      return;
    }
    let i = 0;
    const step = () => {
      if (i >= DEMO.length) {
        finish();
        return;
      }
      const m = DEMO[i];
      const at = i;
      if (m.w === 'cg') {
        setTyping(true);
        later(() => {
          setTyping(false);
          setMessages((prev) => [...prev, m]);
          setProgress(Math.round(((at + 1) / DEMO.length) * 100));
          i++;
          later(step, 1500);
        }, 900);
      } else {
        later(() => {
          setMessages((prev) => [...prev, m]);
          setProgress(Math.round(((at + 1) / DEMO.length) * 100));
          i++;
          later(step, 1300);
        }, 600);
      }
    };
    later(step, 400);
  };

  return (
    <div className="page">
      <div className="page-hero">
        <div className="container">
          <p className="eyebrow">How it works</p>
          <h1 className="h1--sm">From discharge to follow-up, without lifting a finger.</h1>
          <p className="lead">
            Here&apos;s exactly what happens after you go home — and what we&apos;ll
            ask when we call.
          </p>
        </div>
      </div>

      {/* Timeline */}
      <section className="section pt0">
        <div className="container">
          <div className="tl stagger">
            <div className="tl-item">
              <div className="tl-num">1</div>
              <div className="tl-body">
                <h3>We receive your discharge details</h3>
                <p>
                  With your permission, the hospital shares the basics: your name,
                  when you were discharged, which doctor is treating you, and your
                  medicines. Your medical records stay where they belong — with your
                  doctors.
                </p>
                <span className="tl-tag">Takes the hospital 2 minutes</span>
              </div>
            </div>
            <div className="tl-item">
              <div className="tl-num">2</div>
              <div className="tl-body">
                <h3>You get a call within 48 hours</h3>
                <p>
                  At the time you chose — morning, afternoon or evening — from our
                  number 1800 102 4356. Save it, so you know it&apos;s us. If you
                  miss the call, we simply try again the next day.
                </p>
                <span className="tl-tag">You pick the time slot</span>
              </div>
            </div>
            <div className="tl-item">
              <div className="tl-num">3</div>
              <div className="tl-body">
                <h3>A conversation, not a form</h3>
                <p>
                  Speak naturally, in the language you&apos;re comfortable with. We
                  ask how you&apos;re feeling, remind you about medicines, and answer
                  questions. If you&apos;d like, we can book your follow-up visit
                  right there on the call.
                </p>
                <span className="tl-tag">About 10 minutes, in your language</span>
              </div>
            </div>
            <div className="tl-item">
              <div className="tl-num">4</div>
              <div className="tl-body">
                <h3>Everything confirmed by SMS</h3>
                <p>
                  After every call you get a simple message: your reminder schedule,
                  your appointment details, and a number to call if anything feels
                  wrong. Nothing to remember, nothing to write down.
                </p>
                <span className="tl-tag">A written record, every time</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Interactive call demo */}
      <section className="section demo-band">
        <div className="container demo-grid">
          <div className="demo-copy reveal">
            <p className="eyebrow">The call itself</p>
            <h2>No menus. No forms. Just a conversation.</h2>
            <p>
              Press play to see how a check-in call actually feels — a friendly
              voice, plain questions, and everything sorted before you hang up.
            </p>
            <div className="btn-row">
              <button className="btn btn-amber" id="demoPlay" type="button" onClick={() => playAll(false)}>
                <svg className="i" viewBox="0 0 24 24" fill="currentColor" stroke="none" aria-hidden="true" style={{ width: 18, height: 18 }}>
                  <path d="M8 5.5v13l11-6.5Z" />
                </svg>{' '}
                {done ? 'Replay the call' : 'Play the sample call'}
              </button>
            </div>
            <p className="demo-note">Simulated preview with example details — not a real patient.</p>
          </div>
          <div className="demo-stage reveal">
            <div className="phone phone--demo">
              <div className="phone-notch"></div>
              <div className="phone-screen phone-screen--light">
                <div className="demo-head">
                  <div className="demo-ava">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
                      <path d="M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4" />
                    </svg>
                  </div>
                  <div>
                    <div className="demo-name">CareSetu Care Team</div>
                    <div className="demo-sub">Sample call · about 1 min</div>
                  </div>
                  <div className={`eq${playing ? '' : ' eq--static'}`} id="demoEq">
                    <span></span>
                    <span></span>
                    <span></span>
                    <span></span>
                    <span></span>
                    <span></span>
                  </div>
                </div>
                <div className="demo-body">
                  <div className="demo-chat" id="demoChat" ref={chatRef}>
                    <div className="msg msg--sys">This is how your CareSetu call will sound</div>
                    {messages.map((m, i) => (
                      <div className={`msg msg--${m.w}`} key={i}>
                        {m.t}
                      </div>
                    ))}
                    {typing && (
                      <div className="msg msg--cg typing">
                        <span></span>
                        <span></span>
                        <span></span>
                      </div>
                    )}
                  </div>
                  <div className={`demo-done${done ? ' show' : ''}`} id="demoDone">
                    <svg className="check-anim" viewBox="0 0 64 64" aria-hidden="true">
                      <circle cx="32" cy="32" r="28" pathLength="100" />
                      <path d="M21 33.5 29 41.5 44 25" pathLength="100" />
                    </svg>
                    <h4>All set!</h4>
                    <p className="done-sub">
                      Medicine reminder fixed for 2 PM daily. Follow-up booked for
                      Friday, 11 AM.
                    </p>
                    <button className="btn btn-ghost btn-sm" id="demoReplay" type="button" onClick={() => playAll(false)}>
                      Replay
                    </button>
                  </div>
                </div>
                <div className="demo-barwrap">
                  <div className="demo-bartrack">
                    <div className="demo-bar" id="demoBar" style={{ width: `${progress}%` }}></div>
                  </div>
                </div>
              </div>
            </div>
            <button className="skip-btn" id="demoSkip" type="button" onClick={() => playAll(true)}>
              Skip to the end
            </button>
          </div>
        </div>
      </section>

      {/* What we ask */}
      <section className="section">
        <div className="container">
          <div className="sec-head center reveal">
            <p className="eyebrow">On the call</p>
            <h2>What we&apos;ll ask about</h2>
            <p className="lead">Six simple things, every time — so small problems get caught early.</p>
          </div>
          <div className="ask-grid stagger">
            {ASKS.map((ask) => (
              <div className="ask" key={ask}>
                <CheckIcon /> {ask}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Mini CTA */}
      <section className="section pt0">
        <div className="container">
          <div className="cta-band reveal">
            <div className="cta-inner">
              <div className="cta-text">
                <h2>Sounds good?</h2>
                <p>Book your first call — it takes about a minute, and you choose the time.</p>
              </div>
              <Link className="btn btn-white" href="/book">
                Book your call{' '}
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
