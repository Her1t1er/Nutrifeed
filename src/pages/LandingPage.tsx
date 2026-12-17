import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Camera, Sparkles, ClipboardList, Leaf, HandHeart, Lightbulb, LineChart, Mail, MapPin, Phone, Menu, X, ShieldCheck, Users, Languages,
} from 'lucide-react';
import { Logo } from '../components/ui/Logo';
import { ButtonLink } from '../components/ui/Button';
import { LanguageSelector } from '../components/ui/LanguageSelector';
import { FoodIllustration, MealPlate } from '../components/food/FoodIllustration';
import { useI18n } from '../i18n/I18nContext';
import { useAuth } from '../context/AuthContext';
import { FOODS } from '../data/foods';
import type { KnownFoodKey } from '../types';
import { InstallButton } from '../pwa/InstallButton';

const SHOWCASE: KnownFoodKey[] = ['ubugari', 'isombe', 'ibishyimbo', 'ibijumba', 'dodo', 'igitoki', 'sambaza', 'avoka'];

export function LandingPage() {
  const { t, lang } = useI18n();
  const { user } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const startTo = user ? '/app/analyze' : '/login';

  const links = [
    { href: '#how', label: t('nav.howItWorks') },
    { href: '#benefits', label: t('nav.benefits') },
    { href: '#about', label: t('nav.about') },
    { href: '#contact', label: t('nav.contact') },
  ];

  return (
    <div className="landing">
      <a href="#main" className="skip-link">{t('nav.skip')}</a>
      <header className="land-nav">
        <div className="container land-nav-inner">
          <Logo />
          <nav className="land-links" aria-label="Main">
            {links.map((l) => <a key={l.href} href={l.href}>{l.label}</a>)}
          </nav>
          <div className="land-nav-actions">
            <LanguageSelector compact />
            {user
              ? <ButtonLink to="/app" size="sm">{t('nav.dashboard')}</ButtonLink>
              : <>
                  <ButtonLink to="/login" variant="ghost" size="sm" className="hide-sm">{t('nav.login')}</ButtonLink>
                  <ButtonLink to="/register" size="sm" className="hide-sm">{t('nav.getStarted')}</ButtonLink>
                </>}
            <button className="icon-btn land-menu-btn" onClick={() => setMenuOpen((o) => !o)} aria-expanded={menuOpen} aria-label={menuOpen ? t('nav.closeMenu') : t('nav.openMenu')}>
              {menuOpen ? <X size={24} /> : <Menu size={24} />}
            </button>
          </div>
        </div>
        {menuOpen && (
          <nav className="land-mobile-menu container" aria-label="Mobile">
            {links.map((l) => <a key={l.href} href={l.href} onClick={() => setMenuOpen(false)}>{l.label}</a>)}
            {!user && <>
              <Link to="/login">{t('nav.login')}</Link>
              <Link to="/register">{t('nav.getStarted')}</Link>
            </>}
          </nav>
        )}
      </header>

      <main id="main">
        {/* Hero */}
        <section className="hero">
          <div className="container hero-grid">
            <div className="hero-copy">
              <span className="eyebrow"><Leaf size={16} aria-hidden /> {t('landing.eyebrow')}</span>
              <h1>{t('landing.title')}</h1>
              <p className="hero-lead">{t('landing.subtitle')}</p>
              <div className="hero-ctas">
                <ButtonLink to={startTo} size="lg" icon={<Camera size={22} aria-hidden />}>{t('landing.cta')}</ButtonLink>
                <a href="#how" className="btn btn-secondary btn-lg"><span>{t('landing.secondary')}</span></a>
                <InstallButton size="lg" variant="ghost" />
              </div>
              <ul className="hero-trust">
                <li><Users size={18} aria-hidden />{t('landing.trust1')}</li>
                <li><Languages size={18} aria-hidden />{t('landing.trust2')}</li>
              </ul>
            </div>
            <figure className="hero-art">
              <div className="hero-plate">
                <MealPlate foods={['ubugari', 'isombe', 'ibishyimbo']} size={340} label={t('landing.heroCaption')} />
                <div className="hero-chip hero-chip-1"><FoodIllustration food="ubugari" size={36} /> <span><strong>Ubugari</strong> 94%</span></div>
                <div className="hero-chip hero-chip-2"><FoodIllustration food="isombe" size={36} /> <span><strong>Isombe</strong> 88%</span></div>
                <div className="hero-chip hero-chip-3"><FoodIllustration food="ibishyimbo" size={36} /> <span><strong>Ibishyimbo</strong> 81%</span></div>
                <div className="hero-chip hero-chip-rating"><ShieldCheck size={18} aria-hidden /> {t('category.balanced')}</div>
              </div>
              <figcaption>{t('landing.heroCaption')}</figcaption>
            </figure>
          </div>
        </section>

        {/* How it works */}
        <section id="how" className="section">
          <div className="container">
            <div className="section-head">
              <h2>{t('landing.how.title')}</h2>
              <p>{t('landing.how.subtitle')}</p>
            </div>
            <ol className="steps">
              {[
                { icon: Camera, title: t('landing.how.s1.title'), body: t('landing.how.s1.body') },
                { icon: Sparkles, title: t('landing.how.s2.title'), body: t('landing.how.s2.body') },
                { icon: ClipboardList, title: t('landing.how.s3.title'), body: t('landing.how.s3.body') },
              ].map((s, i) => (
                <li key={i} className="card step-card">
                  <span className="step-num" aria-hidden>{i + 1}</span>
                  <span className="step-icon" aria-hidden><s.icon size={28} /></span>
                  <h3>{s.title}</h3>
                  <p>{s.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Foods */}
        <section className="section section-tint">
          <div className="container">
            <div className="section-head"><h2>{t('landing.foods.title')}</h2></div>
            <ul className="food-strip">
              {SHOWCASE.map((k) => (
                <li key={k}>
                  <FoodIllustration food={k} size={72} />
                  <strong>{FOODS[k].localName}</strong>
                  {lang === 'en' && <span>{FOODS[k].englishName}</span>}
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* Benefits */}
        <section id="benefits" className="section">
          <div className="container">
            <div className="section-head">
              <h2>{t('landing.benefits.title')}</h2>
              <p>{t('landing.benefits.subtitle')}</p>
            </div>
            <div className="benefits">
              {[
                { icon: Leaf, title: t('landing.b1.title'), body: t('landing.b1.body') },
                { icon: HandHeart, title: t('landing.b2.title'), body: t('landing.b2.body') },
                { icon: Lightbulb, title: t('landing.b3.title'), body: t('landing.b3.body') },
                { icon: LineChart, title: t('landing.b4.title'), body: t('landing.b4.body') },
              ].map((b, i) => (
                <div key={i} className="card benefit-card">
                  <span className="benefit-icon" aria-hidden><b.icon size={24} /></span>
                  <h3>{b.title}</h3>
                  <p>{b.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* About */}
        <section id="about" className="section section-tint">
          <div className="container about-grid">
            <div>
              <h2>{t('landing.about.title')}</h2>
              <p className="about-body">{t('landing.about.body')}</p>
              <p className="about-note"><ShieldCheck size={20} aria-hidden /> {t('landing.about.note')}</p>
            </div>
            <div className="card cta-card">
              <h3>{t('landing.cta2.title')}</h3>
              <p>{t('landing.cta2.body')}</p>
              <ButtonLink to={startTo} size="lg" variant="accent" icon={<Camera size={22} aria-hidden />}>{t('landing.cta')}</ButtonLink>
            </div>
          </div>
        </section>
      </main>

      <footer id="contact" className="footer">
        <div className="container footer-grid">
          <div>
            <Logo light />
            <p className="footer-tagline">{t('footer.tagline')}</p>
          </div>
          <div>
            <h3>{t('footer.explore')}</h3>
            <ul>
              <li><a href="#how">{t('nav.howItWorks')}</a></li>
              <li><a href="#benefits">{t('nav.benefits')}</a></li>
              <li><a href="#about">{t('nav.about')}</a></li>
              <li><Link to={user ? '/app' : '/login'}>{user ? t('nav.dashboard') : t('nav.login')}</Link></li>
            </ul>
          </div>
          <div>
            <h3>{t('footer.contact')}</h3>
            <ul className="footer-contact">
              <li><Mail size={16} aria-hidden /> contact@nutrifeed.example</li>
              <li><Phone size={16} aria-hidden /> +250 7XX XXX XXX</li>
              <li><MapPin size={16} aria-hidden /> {t('footer.location')}</li>
              <li className="footer-muted">{t('footer.placeholder')}</li>
            </ul>
          </div>
          <div>
            <h3>{t('common.language')}</h3>
            <LanguageSelector />
          </div>
        </div>
        <div className="container footer-bottom">
          <span>{t('footer.rights', { year: new Date().getFullYear() })}</span>
        </div>
      </footer>
    </div>
  );
}
