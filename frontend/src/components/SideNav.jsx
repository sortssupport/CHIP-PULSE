import React, { useEffect, useState } from 'react';

import { 

  LayoutDashboard, 

  PlayCircle, 

  Boxes, 

  Sparkles, 

  Terminal, 

  PieChart,

  Cpu, 

  ArrowUp,

  Sun,

  Moon,

  ChevronLeft,

  ChevronRight,

  Code2,

  Activity

} from 'lucide-react';



const NAV_ITEMS = [
  { id: 'section-overview', label: 'Overview Metrics', icon: LayoutDashboard },
  { id: 'section-execution', label: 'Test Execution', icon: PlayCircle },
  { id: 'section-results', label: 'Results & Summary', icon: PieChart },
  { id: 'section-agents', label: 'IP Agents (12)', icon: Boxes },
  { id: 'section-ai', label: 'AI Root Cause', icon: Sparkles },
  { id: 'section-logs', label: 'Real-Time Logs', icon: Terminal },
  { id: 'section-scope-registers', label: 'Waveform & SVD (Area 3)', icon: Activity },
  { id: 'section-ide', label: 'Embedded Studio IDE', icon: Code2 },
];



export default function SideNav({ theme, onToggleTheme }) {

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

        title="MCU Validation Platform - Scroll to top"

      >

        <div className="side-nav-logo">

          <Cpu size={24} color="var(--accent-color)" />

        </div>

        {!collapsed && (

          <div className="side-nav-brand-text">

            <span className="side-nav-title">MCU Platform</span>

            <span className="side-nav-subtitle">Validation Suite</span>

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

          {!collapsed && <span>Back to Top</span>}

        </button>



        <button 

          className="side-nav-action-btn"

          onClick={onToggleTheme}

          title={theme === 'dark' ? "Switch to Light Mode" : "Switch to Dark Mode"}

        >

          {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}

          {!collapsed && <span>{theme === 'dark' ? 'Light Mode' : 'Dark Mode'}</span>}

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

