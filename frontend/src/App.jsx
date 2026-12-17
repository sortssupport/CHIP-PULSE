import React, { useState } from 'react';

import SideNav from './components/SideNav';

import OverviewDashboard from './components/OverviewDashboard';

import TestExecutionPanel from './components/TestExecutionPanel';

import TestResultPanel from './components/TestResultPanel';

import ReportsLogsPanel from './components/ReportsLogsPanel';

import SystemInfoPanel from './components/SystemInfoPanel';

import AgentsGrid from './components/AgentsGrid';

import AIAnalysisPanel from './components/AIAnalysisPanel';

import RealTimeLogsPanel from './components/RealTimeLogsPanel';

import UARTAgentPopup from './components/AgentPopup/UARTAgentPopup';

import SPIAgentPopup from './components/AgentPopup/SPIAgentPopup';

import I2CAgentPopup from './components/AgentPopup/I2CAgentPopup';

import CANAgentPopup from './components/AgentPopup/CANAgentPopup';

import GPIOAgentPopup from './components/AgentPopup/GPIOAgentPopup';

import EthernetAgentPopup from './components/AgentPopup/EthernetAgentPopup';

import USBAgentPopup from './components/AgentPopup/USBAgentPopup';

import PCIeAgentPopup from './components/AgentPopup/PCIeAgentPopup';

import EMMCAgentPopup from './components/AgentPopup/EMMCAgentPopup';

import HDMIAgentPopup from './components/AgentPopup/HDMIAgentPopup';

import EDPAgentPopup from './components/AgentPopup/EDPAgentPopup';

import TFTAgentPopup from './components/AgentPopup/TFTAgentPopup';

import ADCAgentPopup from './components/AgentPopup/ADCAgentPopup';

import DACAgentPopup from './components/AgentPopup/DACAgentPopup';

import PWMAgentPopup from './components/AgentPopup/PWMAgentPopup';

import AIEngineSelector from './components/AIEngineSelector';

import EmbeddedIDEPanel from './components/EmbeddedIDE/EmbeddedIDEPanel';

import ExternalPhysicalLoopbackModal from './components/ExternalPhysicalLoopbackModal';

import LiveRegisterView from './components/LiveRegisterView';

import HardwareWaveformScope from './components/HardwareWaveformScope';

import { Moon, Sun, Cpu, Code2, Cable, Activity } from 'lucide-react';



function App() {

  const [theme, setTheme] = useState('dark');

  const [activeAgent, setActiveAgent] = useState(null);

  const [showArea4Modal, setShowArea4Modal] = useState(false);



  const toggleTheme = () => {

    const newTheme = theme === 'dark' ? 'light' : 'dark';

    setTheme(newTheme);

    document.documentElement.setAttribute('data-theme', newTheme);

  };



  return (

    <div className="app-layout">

      {/* Side Dashboard Navigation Bar */}

      <SideNav theme={theme} onToggleTheme={toggleTheme} />



      {/* Main Full Dashboard Content Container */}

      <div className="main-dashboard-wrapper">

        <div className="dashboard-container">

          <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingBottom: '1rem', borderBottom: '1px solid var(--border-color)', gap: '1rem', flexWrap: 'wrap' }}>

            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>

              <Cpu size={32} color="var(--accent-color)" />

              <div>

                <h1 style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>MCU BSP/IP Validation Platform</h1>

                <span style={{ color: 'var(--text-secondary)', fontSize: '0.875rem' }}>AI-Powered Embedded Test Manager</span>

              </div>

            </div>



            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>

              <AIEngineSelector />

              <button 
                className="btn"
                onClick={() => setShowArea4Modal(true)}
                title="Open Dedicated Window for Upgrade Area 4: External Physical Wire & Board-Level Loopback Workbench"
                style={{
                  background: 'linear-gradient(135deg, #0284c7 0%, #2563eb 100%)',
                  color: '#ffffff',
                  border: '1px solid #38bdf8',
                  boxShadow: '0 0 16px rgba(56, 189, 248, 0.45)',
                  fontWeight: 700,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  padding: '0.5rem 1.1rem',
                  borderRadius: '8px',
                  cursor: 'pointer',
                  fontSize: '0.875rem'
                }}
              >
                <Cable size={18} color="#fff" />
                <span>🔌 Physical Wire Workbench (Area 4)</span>
              </button>

              <button 

                className="btn btn-primary"

                onClick={() => {

                  const el = document.getElementById('section-ide');

                  if (el) el.scrollIntoView({ behavior: 'smooth' });

                }}

                title="Open Embedded C/C++ & Python IDE"

              >

                <Code2 size={18} />

                <span>Embedded Studio IDE</span>

              </button>

              <button className="btn btn-secondary" onClick={toggleTheme}>

                {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}

                {theme === 'dark' ? 'Light Mode' : 'Dark Mode'}

              </button>

            </div>

          </header>



          {/* Section 1: Overview Metric Cards + Reports & Analysis + Hardware System Info */}

          <div id="section-overview" className="top-overview-row" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem' }}>

            <OverviewDashboard />

            <ReportsLogsPanel />

            <SystemInfoPanel />

          </div>





          {/* Section 2: Live Test Execution Panel (100% Full Width - Expands to Fit Window) */}

          <div id="section-execution" style={{ width: '100%', minWidth: 0 }}>

            <TestExecutionPanel onOpenAgentPopup={(name) => setActiveAgent(name)} />

          </div>



          {/* Section 3: Validation Summary & Results */}

          <div id="section-results" style={{ width: '100%', minWidth: 0 }}>

            <TestResultPanel />

          </div>



          {/* Section 4: IP Agents Grid */}

          <div id="section-agents">

            <AgentsGrid onAgentClick={(name) => {

              console.log("Agent clicked:", name);

              setActiveAgent(name);

            }} />

          </div>



          {/* Section 5 & 6: AI Analysis Panel + Real Time Logs Panel */}

          <div className="grid-2">

            <div id="section-ai">

              <AIAnalysisPanel />

            </div>

            <div id="section-logs">

              <RealTimeLogsPanel />

            </div>

          </div>

          {/* Section 7: Live Hardware Waveform Scope & CMSIS-SVD Register View (Upgrade Area 3) */}

          <div id="section-scope-registers" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(450px, 1fr))', gap: '1.25rem', marginTop: '1.5rem' }}>

            <HardwareWaveformScope />

            <LiveRegisterView />

          </div>

          {/* Embedded Studio IDE: In-Platform C/C++ & Python IDE, Compiler & AI Code Intelligence */}

          <div id="section-ide" style={{ width: '100%', minWidth: 0, marginTop: '1.5rem', marginBottom: '1.5rem' }}>

            <EmbeddedIDEPanel onOpenValidation={() => {

              const el = document.getElementById('section-execution');

              if (el) el.scrollIntoView({ behavior: 'smooth' });

            }} />

          </div>


        </div>

      </div>



      {/* Upgrade Area 4: Dedicated Physical Wire & Board-Level Loopback Workbench Modal */}

      <ExternalPhysicalLoopbackModal 

        isOpen={showArea4Modal} 

        onClose={() => setShowArea4Modal(false)} 

      />



      {/* Global Popups for 12 IP Agents */}

      {activeAgent === 'UART Agent' && (

        <UARTAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'SPI Agent' && (

        <SPIAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'I2C Agent' && (

        <I2CAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'CAN Agent' && (

        <CANAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'GPIO Agent' && (

        <GPIOAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'Ethernet Agent' && (

        <EthernetAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'USB Agent' && (

        <USBAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'PCIe Agent' && (

        <PCIeAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'eMMC Agent' && (

        <EMMCAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'HDMI Agent' && (

        <HDMIAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'eDP Agent' && (

        <EDPAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'TFT Agent' && (

        <TFTAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'ADC Agent' && (

        <ADCAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'DAC Agent' && (

        <DACAgentPopup onClose={() => setActiveAgent(null)} />

      )}

      {activeAgent === 'PWM Agent' && (

        <PWMAgentPopup onClose={() => setActiveAgent(null)} />

      )}

    </div>

  );

}



export default App;

