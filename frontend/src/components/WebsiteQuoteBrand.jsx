import React from 'react';
import { Link } from 'react-router-dom';
import logo from '../assets/myhomebro_logo.png';
import MyHomeBroWordmark from './MyHomeBroWordmark.jsx';
import './WebsiteQuoteTheme.css';

export default function WebsiteQuoteBrand({ to = '/', className = '', section = false }) {
  return (
    <Link to={to} className={`website-quote-brand ${className}`} aria-label="MyHomeBro">
      <img src={logo} alt="" width="40" height="40" />
      <span className="website-quote-brand-name">
        <MyHomeBroWordmark />
        {section && <small>WEB DESIGN</small>}
      </span>
    </Link>
  );
}
