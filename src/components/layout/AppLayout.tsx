import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { LogOut, Menu, X } from 'lucide-react';
import { Logo } from '../ui/Logo';
import { LanguageSelector } from '../ui/LanguageSelector';
import { DemoBanner } from '../ui/DemoBanner';
import { useI18n } from '../../i18n/I18nContext';
import { useAuth } from '../../context/AuthContext';
import { NAV_ITEMS, type NavItem } from './navItems';
import { InstallButton } from '../../pwa/InstallButton';

function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]!.toUpperCase()).join('');
}

/** The signed-in app shell. `nav` and `home` let the administrator area reuse it with its own menu. */
export function AppLayout({ nav = NAV_ITEMS, home = '/app' }: { nav?: NavItem[]; home?: string }) {
  const { t } = useI18n();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => { setDrawerOpen(false); window.scrollTo(0, 0); }, [location.pathname]);

  const doLogout = () => { logout(); navigate('/'); };

  const sidebar = (
    <>
      <nav className="side-nav" aria-label="Main">
        {nav.map(({ to, label, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end} className={({ isActive }) => `side-link ${isActive ? 'active' : ''}`}>
            <Icon size={22} aria-hidden />
            <span>{t(label)}</span>
          </NavLink>
        ))}
      </nav>
      <div className="side-footer">
        <InstallButton block />
        {user && (
          <div className="user-chip">
            <span className="avatar" aria-hidden>{initials(user.name)}</span>
            <div className="user-chip-text">
              <strong>{user.name}</strong>
              <span>{t(`auth.role.${user.role}`)}</span>
            </div>
          </div>
        )}
        <button className="side-link side-logout" onClick={doLogout}>
          <LogOut size={22} aria-hidden /><span>{t('nav.logout')}</span>
        </button>
      </div>
    </>
  );

  return (
    <div className="app-shell">
      <a href="#main" className="skip-link">{t('nav.skip')}</a>
      <aside className="sidebar" aria-label="Sidebar">
        <div className="sidebar-brand"><Logo to={home} /></div>
        {sidebar}
      </aside>

      {drawerOpen && <div className="drawer-backdrop" onClick={() => setDrawerOpen(false)} aria-hidden />}
      {drawerOpen && (
      <aside className="drawer" aria-label="Menu">
        <div className="sidebar-brand">
          <Logo to={home} />
          <button className="icon-btn" onClick={() => setDrawerOpen(false)} aria-label={t('nav.closeMenu')}><X size={22} /></button>
        </div>
        <div className="drawer-lang"><LanguageSelector /></div>
        {sidebar}
      </aside>
      )}

      <div className="app-main">
        <DemoBanner />
        <header className="topbar">
          <button className="icon-btn topbar-menu" onClick={() => setDrawerOpen(true)} aria-label={t('nav.openMenu')} aria-expanded={drawerOpen}>
            <Menu size={24} />
          </button>
          <div className="topbar-logo"><Logo to={home} /></div>
          <div className="topbar-spacer" />
          <LanguageSelector compact />
        </header>
        <main id="main" className="app-content" tabIndex={-1}>
          <Outlet />
        </main>
      </div>

      <nav className="bottom-nav" aria-label="Quick">
        {nav.map(({ to, short, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end} className={({ isActive }) => `bottom-link ${to === '/app/analyze' ? 'bottom-fab' : ''} ${isActive ? 'active' : ''}`}>
            <span className="bottom-icon"><Icon size={to === '/app/analyze' ? 26 : 22} aria-hidden /></span>
            <span className="bottom-label">{t(short)}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
