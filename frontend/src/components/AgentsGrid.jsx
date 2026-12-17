import React, { useEffect, useState } from 'react';
import { getAgents } from '../services/api';
import AgentCard from './AgentCard';
import { Cpu } from 'lucide-react';

const CATEGORIES = {
  "Low Speed": ["UART Agent", "I2C Agent", "SPI Agent", "CAN Agent", "GPIO Agent", "ADC Agent", "DAC Agent", "PWM Agent"],
  "High Speed": ["PCIe Agent", "USB Agent", "Ethernet Agent", "eMMC Agent"],
  "Multi Media": ["HDMI Agent", "eDP Agent", "TFT Agent"]
};

export default function AgentsGrid({ onAgentClick }) {
  const [agents, setAgents] = useState([]);
  const [activeTab, setActiveTab] = useState("Low Speed");

  useEffect(() => {
    const fetchAgents = () => getAgents().then(setAgents);
    fetchAgents();
    const interval = setInterval(fetchAgents, 1000);

    const handleUpdate = () => fetchAgents();
    window.addEventListener('mcu-agent-stats-updated', handleUpdate);

    return () => {
      clearInterval(interval);
      window.removeEventListener('mcu-agent-stats-updated', handleUpdate);
    };
  }, []);

  const filteredAgents = agents.filter(agent => {
    const categoryAgents = CATEGORIES[activeTab] || [];
    return categoryAgents.includes(agent.name);
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '2rem', padding: '0 0.5rem' }}>
        <h2 className="panel-title" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Cpu size={20} /> Test Agents
        </h2>
        <div style={{ display: 'flex', gap: '1rem', borderBottom: '1px solid var(--border-color)', paddingBottom: '2px' }}>
          {Object.keys(CATEGORIES).map(tab => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              style={{
                background: activeTab === tab ? 'rgba(59, 130, 246, 0.12)' : 'transparent',
                color: activeTab === tab ? 'var(--c-blue)' : 'var(--text-secondary)',
                border: 'none',
                borderBottom: activeTab === tab ? '3px solid var(--c-blue)' : '3px solid transparent',
                textDecoration: 'underline',
                textUnderlineOffset: '6px',
                textDecorationColor: activeTab === tab ? 'var(--c-blue)' : 'rgba(14, 22, 38, 0.11)',
                padding: '0.5rem 1.25rem',
                borderRadius: '6px 6px 0 0',
                cursor: 'pointer',
                fontWeight: '600',
                fontSize: '0.95rem',
                transition: 'all 0.2s ease',
                outline: 'none'
              }}
            >
              {tab === 'Multi Media' ? 'Display' : tab}
            </button>
          ))}
        </div>
      </div>
      <div className="grid-3" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))' }}>
        {filteredAgents.map(agent => (
          <AgentCard key={agent.name} agent={agent} onClick={() => onAgentClick(agent.name)} />
        ))}
      </div>
    </div>
  );
}
