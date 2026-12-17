import React, { useEffect, useState } from 'react';

import {
  Gauge,
  Play,
  BarChart3,
  Cpu,
  Lightbulb,
  ScrollText,
  AudioWaveform,
  FileCode2,
  Settings,
  ArrowUp,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';

import ChipPulseLogo from './brand/ChipPulseLogo';



const NAV_ITEMS = [
  { id: 'section-overview', label: 'Overview', icon: Gauge },
  { id: 'section-execution', label: 'Run Tests', icon: Play },
  { id: 'section-results', label: 'Results', icon: BarChart3 },
  { id: 'section-agents', label: 'Test Agents', icon: Cpu },
  { id: 'section-ai', label: 'AI Help', icon: Lightbulb },
  { id: 'section-logs', label: 'Live Logs', icon: ScrollText },
  { id: 'section-scope-registers', label: 'Signals & Registers', icon: AudioWaveform },
  { id: 'section-ide', label: 'Code Editor', icon: FileCode2 },
  { id: 'section-settings', label: 'Settings', icon: Settings },
];



export default function SideNav() {

  const [activeSection, setActiveSection] = useState('section-overview');

  // Default to closed/collapsed as requested by user

  const [collapsed, setCollapsed] = useState(true);



  useEffect(() => {

    const handleScroll = () => {

      const scrollPosition = window.scrollY + 180;

      for (let i = NAV_ITEMS.length - 1; i >= 0; i--) {

        const section = document.getElementById(NAV_ITEMS[i].id);

        if (section) {

          const top = section.offsetTop;

          if (scrollPosition >= top) {

            setActiveSection(NAV_ITEMS[i].id);

            break;

          }

        }

      }

    };



    window.addEventListener('scroll', handleScroll, { passive: true });

    handleScroll();

    return () => window.removeEventListener('scroll', handleScroll);

  }, []);



  const scrollTo = (id) => {

    const el = document.getElementById(id);

    if (el) {

      const yOffset = -20;

      const y = el.getBoundingClientRect().top + window.pageYOffset + yOffset;

      window.scrollTo({ top: y, behavior: 'smooth' });

      setActiveSection(id);

    }

  };



  const scrollToTop = () => {

    window.scrollTo({ top: 0, behavior: 'smooth' });

    setActiveSection('section-overview');

  };



  return (

    <aside className={`side-dashboard-nav ${collapsed ? 'collapsed' : ''}`}>

      {/* Brand Header */}

      <div 

        className="side-nav-header" 

        onClick={scrollToTop} 

        style={{ cursor: 'pointer' }}

        title="CHIPPULSE - Scroll to top"

      >

        <div className="side-nav-logo">

          <ChipPulseLogo size={34} animated={false} />

        </div>

        {!collapsed && (

          <div className="side-nav-brand-text">

            <span className="side-nav-title">CHIPPULSE</span>

            <span className="side-nav-subtitle">Chip Testing</span>

          </div>

        )}

      </div>



      {/* Flat List of Navigation Items */}

      <div className="side-nav-menu">

        {NAV_ITEMS.map((item) => {

          const Icon = item.icon;

          const isActive = activeSection === item.id;

          return (

            <button

              key={item.id}

              onClick={() => scrollTo(item.id)}

              className={`side-nav-btn ${isActive ? 'active' : ''}`}

              title={item.label}

            >

              <span className="side-nav-icon">

                <Icon size={18} />

              </span>

              {!collapsed && <span className="side-nav-label">{item.label}</span>}

              {isActive && <div className="side-nav-active-pill" />}

            </button>

          );

        })}

      </div>



      {/* Bottom Controls */}

      <div className="side-nav-footer">

        <button 

          className="side-nav-action-btn"

          onClick={scrollToTop}

          title="Scroll to Top"

        >

          <ArrowUp size={16} />

          {!collapsed && <span>Back to top</span>}

        </button>







        <button 

          className="side-nav-toggle-collapse"

          onClick={() => setCollapsed(!collapsed)}

          title={collapsed ? "Expand Side Dashboard" : "Collapse Side Dashboard"}

        >

          {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}

        </button>

      </div>

    </aside>

  );

}

