import Link from 'next/link';

export default function SiteFooter() {
  return (
    <footer className="footer">
      <div className="container foot-grid">
        <div className="foot-brand">
          <Link className="brand" href="/" aria-label="CareSetu — home">
            <svg className="brand-mark" viewBox="0 0 40 40" aria-hidden="true">
              <rect x="1" y="1" width="38" height="38" rx="12" fill="#1B3A33" />
              <rect x="10" y="16" width="3.6" height="8" rx="1.8" fill="#7FD1C0" />
              <rect x="16" y="11" width="3.6" height="18" rx="1.8" fill="#E2A23B" />
              <rect x="22" y="13.5" width="3.6" height="13" rx="1.8" fill="#7FD1C0" />
              <rect x="28" y="17.5" width="3.6" height="5" rx="1.8" fill="#7FD1C0" />
            </svg>
            <span className="brand-name">CareSetu</span>
          </Link>
          <p>
            A friendly phone call that keeps recovery on track — reminders,
            follow-up bookings and answers, right after the hospital.
          </p>
          <p className="foot-langs">
            Calls available in English, Hindi, Tamil, Telugu, Marathi, Bengali,
            Kannada and Malayalam.
          </p>
        </div>
        <div className="foot">
          <h4>Explore</h4>
          <ul>
            <li>
              <Link href="/how-it-works">How it works</Link>
            </li>
            <li>
              <Link href="/doctors">Doctors</Link>
            </li>
            <li>
              <Link href="/about">About us</Link>
            </li>
            <li>
              <Link href="/help">Help &amp; FAQs</Link>
            </li>
          </ul>
        </div>
        <div className="foot">
          <h4>Get started</h4>
          <ul>
            <li>
              <Link href="/book">Book your call</Link>
            </li>
            <li>
              <Link href="/help">Talk to our team</Link>
            </li>
            <li>
              <Link href="/help">Frequently asked</Link>
            </li>
          </ul>
        </div>
        <div className="foot">
          <h4>Contact</h4>
          <p>
            Toll-free <strong>1800 102 4356</strong>
            <br />
            care@caresetu.health
            <br />
            Mon–Sat, 9 AM – 7 PM
          </p>
        </div>
      </div>
      <div className="container foot-note">
        <span>
          © 2026 CareSetu Health. A design template — names, numbers and figures
          are illustrative.
        </span>
        <span>Made with care.</span>
      </div>
    </footer>
  );
}
