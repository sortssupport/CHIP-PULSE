import React, { useRef, useState } from 'react';

import SideNav from './components/SideNav';

import OverviewDashboard from './components/OverviewDashboard';

import TestExecutionPanel from './components/TestExecutionPanel';

import TestResultPanel from './components/TestResultPanel';

import ReportsLogsPanel from './components/ReportsLogsPanel';

import SettingsPanel from './components/SettingsPanel';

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

import { FileCode2, Cable } from 'lucide-react';

import ChipPulseLogo from './components/brand/ChipPulseLogo';

import WaveField from './components/brand/WaveField';

import useChipPulseFx from './components/brand/useChipPulseFx';



function App() {

  const [activeAgent, setActiveAgent] = useState(null);

  const [showArea4Modal, setShowArea4Modal] = useState(false);



  const dashRef = useRef(null);

  useChipPulseFx(dashRef);



  return (

    <div className="app-layout">

      <WaveField />

      {/* Side Dashboard Navigation Bar */}

      <SideNav />



      {/* Main Full Dashboard Content Container */}

      <div className="main-dashboard-wrapper">

        <div className="dashboard-container" ref={dashRef}>

          <header className="cp-masthead">

            <div className="cp-brand">

              <ChipPulseLogo size={58} className="cp-brand-mark" />

              <div className="cp-brand-text">

                <h1 className="cp-wordmark">CHIP<span className="cp-wordmark-pulse">PULSE</span></h1>

                <span className="cp-tagline"><b>Chip Testing Platform</b> · Test your board with AI</span>

              </div>

            </div>

            <div className="cp-actions">

              <AIEngineSelector />

              <button
                className="btn btn-pulse"
                onClick={() => setShowArea4Modal(true)}
                title="Open Dedicated Window for Upgrade Area 4: External Physical Wire & Board-Level Loopback Workbench"
              >
                <Cable size={18} />
                <span>Wire Check</span>
              </button>

              <button
                className="btn btn-primary"
                onClick={() => {
                  const el = document.getElementById('section-ide');
                  if (el) el.scrollIntoView({ behavior: 'smooth' });
                }}
                title="Open Embedded C/C++ & Python IDE"
              >
                <FileCode2 size={18} />
                <span>Code Editor</span>
              </button>

            </div>

            <svg className="cp-ecg" viewBox="0 0 1400 34" preserveAspectRatio="none" aria-hidden="true">
              <path className="cp-ecg-base" d="M0 24 H420 L432 24 L440 10 L450 32 L462 2 L474 30 L484 20 L492 24 H1400" />
              <path className="cp-ecg-run" d="M0 24 H420 L432 24 L440 10 L450 32 L462 2 L474 30 L484 20 L492 24 H1400" />
            </svg>

          </header>



          {/* Section 1: Overview Metric Cards + Reports & Analysis + Hardware System Info */}

          <div id="section-overview" className="top-overview-row" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem' }}>

            <OverviewDashboard />

            <ReportsLogsPanel />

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

          {/* Settings: board info and service status */}

          <div id="section-settings" style={{ width: '100%', minWidth: 0, marginBottom: '1.5rem' }}>

            <SettingsPanel />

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

