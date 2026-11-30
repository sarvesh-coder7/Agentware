import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import logoImg from '../assets/logo.jpg';

export const Navbar: React.FC = () => {
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  const active = (p: string) => loc.pathname === p ? 'active' : '';

  return (
    <header className="site-header" style={{ position: 'relative' }}>
      <nav className="navbar">
        <Link to="/" className="brand" aria-label="Zyro Home">
          <span className="brand-icon-wrap">
            <img
              src={logoImg}
              alt="Zyro"
              className="brand-logo"
            />
          </span>
          <span className="brand-name">ZYRO</span>
        </Link>

        <div className={`nav-links ${open ? 'open' : ''}`}>
          <Link to="/" className={active('/')} onClick={() => setOpen(false)}>Home</Link>
          <Link to="/dashboard" className={active('/dashboard')} onClick={() => setOpen(false)}>Dashboard</Link>
          <Link to="/new-analysis" className={active('/new-analysis')} onClick={() => setOpen(false)}>New Analysis</Link>
          <Link to="/reports" className={active('/reports')} onClick={() => setOpen(false)}>Reports</Link>
          <Link to="/about" className={active('/about')} onClick={() => setOpen(false)}>About</Link>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div className="nav-auth">
            <Link to="/login" className="nav-login">LOGIN ↗</Link>
          </div>
          <button
            className="menu-btn"
            style={{ background: 'none', border: '2px solid #000', padding: '6px 10px', cursor: 'pointer', display: 'none' }}
            onClick={() => setOpen(!open)}
            aria-label="Toggle menu"
          >
            {open ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </nav>
    </header>
  );
};
