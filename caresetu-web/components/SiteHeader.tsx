'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

const NAV = [
  { href: '/how-it-works', label: 'How it works', key: '/how-it-works' },
  { href: '/doctors', label: 'Doctors', key: '/doctors' },
  { href: '/about', label: 'About', key: '/about' },
  { href: '/help', label: 'Help', key: '/help' },
];

function BrandMark() {
  return (
    <svg className="brand-mark" viewBox="0 0 40 40" aria-hidden="true">
      <rect x="1" y="1" width="38" height="38" rx="12" fill="#106B5F" />
      <rect x="10" y="16" width="3.6" height="8" rx="1.8" fill="#7FD1C0" />
      <rect x="16" y="11" width="3.6" height="18" rx="1.8" fill="#E2A23B" />
      <rect x="22" y="13.5" width="3.6" height="13" rx="1.8" fill="#7FD1C0" />
      <rect x="28" y="17.5" width="3.6" height="5" rx="1.8" fill="#7FD1C0" />
    </svg>
  );
}

export default function SiteHeader() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 10);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  // `.nav-open` on <body> drives the mobile-nav CSS + scroll lock.
  useEffect(() => {
    document.body.classList.toggle('nav-open', open);
    return () => document.body.classList.remove('nav-open');
  }, [open ]);

  // Close the mobile menu on route change.
  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  return (
    <header className={`header${scrolled ? ' scrolled' : ''}`}>
      <div className="container header-in">
        <Link className="brand" href="/" aria-label="CareSetu — home">
          <BrandMark />
          <span className="brand-name">CareSetu</span>
        </Link>
        <nav className="nav" aria-label="Main navigation">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={pathname === item.key ? 'active' : undefined}
            >
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="header-cta">
          <Link className="btn btn-primary btn-sm" href="/book">
            Book a call
          </Link>
          <button
            className="burger"
            type="button"
            aria-expanded={open ? 'true' : 'false'}
            aria-controls="mnav"
            aria-label="Toggle menu"
            onClick={() => setOpen((v) => !v)}
          >
            <span></span>
            <span></span>
          </button>
        </div>
      </div>
      <div className="mnav" id="mnav">
        <div className="container mnav-in">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={pathname === item.key ? 'active' : undefined}
            >
              {item.label}
            </Link>
          ))}
          <Link className="btn btn-primary" href="/book">
            Book a call
          </Link>
        </div>
      </div>
    </header>
  );
}
