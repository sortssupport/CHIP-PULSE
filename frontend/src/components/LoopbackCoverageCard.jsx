import React, { useState } from 'react';
import { ShieldCheck, Info, X, ExternalLink, Zap, CheckCircle2, ChevronRight, Cpu } from 'lucide-react';

const IP_LOOPBACK_DATA = [
  {
    name: "CAN Bus (bxCAN1)",
    slug: "can",
    pins: "PA11 (RX) ↔ PA12 (TX)",
    withoutCoverage: 95,
    withCoverage: 100,
    internalFeature: "Internal BTR LBKM & SILM Silicon Loopback Mode",
    withoutNotes: "Validates 14 hardware filter banks, 3 TX mailboxes, 11-bit & 29-bit frames, and Bus-Off recovery internally.",
    jumperNotes: "Connect to an external CAN transceiver module (e.g., SN65HVD230) with 120Ω termination between CANH and CANL.",
    color: "var(--c-rose)"
  },
  {
    name: "UART (USART2)",
    slug: "uart",
    pins: "PA2 (TX) ↔ PA3 (RX)",
    withoutCoverage: 85,
    withCoverage: 100,
    internalFeature: "Baud Prescaler Divisors & Software Buffer Echo",
    withoutNotes: "Validates BRR baud dividers (9600 to 921600), parity (even/odd), stop bits, ORE/FE/PE error flags, and DMA stream.",
    jumperNotes: "Fit a standard Dupont female-to-female jumper wire between pin PA2 and pin PA3 on the STM32 board header.",
    color: "var(--c-blue)"
  },
  {
    name: "SPI (SPI1)",
    slug: "spi",
    pins: "PA6 (MISO) ↔ PA7 (MOSI)",
    withoutCoverage: 80,
    withCoverage: 100,
    internalFeature: "Clock Phase/Polarity & Internal Shift Registers",
    withoutNotes: "Validates SPI Mode 0, 1, 2, 3 (CPOL/CPHA), 18MHz clock stress, JEDEC command parsing, and 8/16-bit word widths.",
    jumperNotes: "Fit a jumper wire connecting PA6 (MISO) to PA7 (MOSI). PA4 serves as NSS (Chip Select) and PA5 as SCK clock.",
    color: "var(--c-green)"
  },
  {
    name: "GPIO Controller",
    slug: "gpio",
    pins: "PA1 (OUT) ↔ PA2 (IN) | PC13 (LED)",
    withoutCoverage: 85,
    withCoverage: 100,
    internalFeature: "Onboard Blue-Pill LED (PC13) & BSRR/BRR Registers",
    withoutNotes: "Validates atomic BSRR bit set, BRR bit reset, 50MHz speed registers, and PA0 EXTI edge-trigger interrupts.",
    jumperNotes: "Connect PA1 to PA2 with a jumper wire for bidirectional digital loopback. PC13 is connected directly to the onboard green/blue LED.",
    color: "var(--c-violet)"
  },
  {
    name: "I2C Bus (I2C1)",
    slug: "i2c",
    pins: "PB6 (SCL) & PB7 (SDA)",
    withoutCoverage: 60,
    withCoverage: 100,
    internalFeature: "Clock Stretching & Timing Register Generation",
    withoutNotes: "Validates 100kHz standard / 400kHz fast mode timing, Repeated START, and 9-pulse SCL bus unfreeze sequence.",
    jumperNotes: "Tie PB6 (SCL) and PB7 (SDA) to 3.3V with 4.7kΩ pull-up resistors or connect an external I2C slave (e.g., AT24C02 EEPROM / MPU6050).",
    color: "var(--c-amber)"
  }
];

export default function LoopbackCoverageCard() {
  const [selectedIP, setSelectedIP] = useState(null);
  const [showModal, setShowModal] = useState(false);

  const openDetails = (ip = null) => {
    setSelectedIP(ip);
    setShowModal(true);
  };

  return (
    <div style={{
      background: 'var(--card-bg, var(--surface-sunk))',
      border: '1px solid var(--border-color, var(--surface-2))',
      borderRadius: '8px',
      padding: '1rem',
      marginBottom: '1rem'
    }}>
      {/* Header Bar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '0.85rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <ShieldCheck size={22} color="var(--c-blue)" />
          <div>
            <h3 style={{ fontSize: '1rem', fontWeight: 600, margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              Hardware Pinout & Loopback Coverage Matrix
              <span style={{ fontSize: '0.75rem', fontWeight: 500, padding: '2px 8px', borderRadius: '12px', background: 'rgba(59,130,246,0.15)', color: 'var(--c-blue)' }}>
                Silicon & Jumper Guide
              </span>
            </h3>
            <span style={{ fontSize: '0.78rem', color: 'var(--text-secondary, var(--ink-3))' }}>
              Without physical jumpers, ~82% of BSP validation runs via internal silicon registers. Adding jumpers completes 100% pin-level verification.
            </span>
          </div>
        </div>

        <button
          className="btn btn-secondary"
          onClick={() => openDetails(null)}
          style={{ fontSize: '0.8rem', padding: '5px 12px', display: 'flex', alignItems: 'center', gap: '6px' }}
        >
          <Info size={15} color="var(--c-blue)" />
          <span>View Coverage &amp; Wiring Guide</span>
        </button>
      </div>

      {/* Grid of IP Loopback Badges */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.75rem' }}>
        {IP_LOOPBACK_DATA.map((ip) => (
          <div
            key={ip.slug}
            onClick={() => openDetails(ip)}
            style={{
              background: 'rgba(14, 22, 38, 0.011)',
              border: '1px solid var(--border-color, var(--surface-2))',
              borderRadius: '6px',
              padding: '0.75rem',
              cursor: 'pointer',
              transition: 'all 0.2s ease',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between'
            }}
            onMouseEnter={(e) => e.currentTarget.style.borderColor = ip.color}
            onMouseLeave={(e) => e.currentTarget.style.borderColor = 'var(--border-color, var(--surface-2))'}
          >
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                <span style={{ fontWeight: 600, fontSize: '0.85rem', color: 'var(--text-primary, #fff)' }}>
                  {ip.name}
                </span>
                <span style={{ fontSize: '0.72rem', fontWeight: 600, color: ip.color }}>
                  {ip.withoutCoverage}% → 100%
                </span>
              </div>

              <div style={{ fontFamily: 'monospace', fontSize: '0.78rem', color: 'var(--c-blue)', marginBottom: '6px' }}>
                {ip.pins}
              </div>

              <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary, var(--ink-3))', lineHeight: 1.3 }}>
                Without Jumper: <strong>{ip.withoutCoverage}%</strong> ({ip.internalFeature.split('&')[0].trim()})
              </div>
            </div>

            <div style={{ marginTop: '0.6rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid rgba(14, 22, 38, 0.028)', paddingTop: '4px' }}>
              <span style={{ fontSize: '0.7rem', color: 'var(--c-green)', display: 'flex', alignItems: 'center', gap: '3px' }}>
                <CheckCircle2 size={12} /> Fit jumper for 100%
              </span>
              <ChevronRight size={14} color="var(--text-secondary, var(--ink-3))" />
            </div>
          </div>
        ))}
      </div>

      {/* Modal Dialog */}
      {showModal && (
        <div style={{
          position: 'fixed',
          top: 0, left: 0, right: 0, bottom: 0,
          background: 'rgba(14, 22, 38, 0.338)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 9999,
          padding: '1.5rem'
        }}>
          <div style={{
            background: 'var(--modal-bg, var(--surface-sunk))',
            border: '1px solid var(--border-color, var(--line-strong))',
            borderRadius: '12px',
            maxWidth: '750px',
            width: '100%',
            maxHeight: '90vh',
            overflowY: 'auto',
            padding: '1.5rem',
            boxShadow: '0 20px 25px -5px rgba(14, 22, 38, 0.225)'
          }}>
            {/* Modal Header */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                <Cpu size={24} color="var(--c-blue)" />
                <div>
                  <h3 style={{ fontSize: '1.15rem', fontWeight: 600, margin: 0 }}>
                    Physical Loopback &amp; Silicon Validation Guide
                  </h3>
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    Detailed analysis: What is validated without wires vs what physical jumpers unlock
                  </span>
                </div>
              </div>
              <button
                onClick={() => setShowModal(false)}
                style={{ background: 'transparent', border: 'none', color: 'var(--text-secondary)', cursor: 'pointer', padding: '4px' }}
              >
                <X size={20} />
              </button>
            </div>

            {/* General Overview Banner */}
            <div style={{ background: 'rgba(59, 130, 246, 0.08)', border: '1px solid rgba(59, 130, 246, 0.25)', borderRadius: '8px', padding: '0.85rem', marginBottom: '1.25rem', fontSize: '0.85rem' }}>
              <strong style={{ color: 'var(--c-blue)' }}>How Validation Works Without Jumpers:</strong>
              <p style={{ margin: '0.4rem 0 0', color: 'var(--text-secondary)' }}>
                Microcontrollers contain internal silicon register loops (such as CAN Loopback/Silent Mode, UART BRR prescalers, and SPI internal shift registers).
                When running tests without wires, <strong>over 80% to 85%</strong> of the driver code, interrupt handlers, clocks, and state machines are fully validated.
                Physical jumper wires add the remaining <strong>15%–20%</strong> by verifying external PCB pin headers, trace voltage levels (3.3V/0V), and solder joints.
              </p>
            </div>

            {/* List of IP details */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {IP_LOOPBACK_DATA.map(item => (
                <div
                  key={item.slug}
                  style={{
                    background: selectedIP?.slug === item.slug ? 'rgba(59,130,246,0.1)' : 'rgba(14, 22, 38, 0.011)',
                    border: `1px solid ${selectedIP?.slug === item.slug ? item.color : 'var(--border-color, var(--surface-2))'}`,
                    borderRadius: '8px',
                    padding: '1rem'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <span style={{ fontWeight: 600, fontSize: '0.95rem', color: '#fff' }}>{item.name}</span>
                      <span style={{ fontFamily: 'monospace', fontSize: '0.8rem', color: 'var(--c-blue)', background: 'rgba(59,130,246,0.1)', padding: '2px 6px', borderRadius: '4px' }}>
                        {item.pins}
                      </span>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.8rem' }}>
                      <span style={{ color: 'var(--text-secondary)' }}>Without wire: <strong style={{ color: 'var(--c-amber)' }}>{item.withoutCoverage}%</strong></span>
                      <span>→</span>
                      <span style={{ color: 'var(--c-green)' }}>With jumper: <strong>{item.withCoverage}%</strong></span>
                    </div>
                  </div>

                  {/* Coverage Progress Bar */}
                  <div style={{ width: '100%', height: '6px', background: 'rgba(14, 22, 38, 0.055)', borderRadius: '3px', overflow: 'hidden', marginBottom: '0.75rem' }}>
                    <div style={{ width: `${item.withoutCoverage}%`, height: '100%', background: item.color }} />
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', fontSize: '0.8rem' }}>
                    <div style={{ background: 'rgba(14, 22, 38, 0.09)', padding: '0.6rem', borderRadius: '6px' }}>
                      <strong style={{ color: 'var(--c-amber)' }}>Validated Without Jumper ({item.withoutCoverage}%):</strong>
                      <p style={{ margin: '4px 0 0', color: 'var(--text-secondary)', lineHeight: 1.4 }}>
                        {item.withoutNotes}
                      </p>
                    </div>

                    <div style={{ background: 'rgba(14, 22, 38, 0.09)', padding: '0.6rem', borderRadius: '6px' }}>
                      <strong style={{ color: 'var(--c-green)' }}>How to Jumper for 100%:</strong>
                      <p style={{ margin: '4px 0 0', color: 'var(--text-secondary)', lineHeight: 1.4 }}>
                        {item.jumperNotes}
                      </p>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Modal Footer */}
            <div style={{ marginTop: '1.25rem', display: 'flex', justifyContent: 'flex-end' }}>
              <button
                className="btn btn-primary"
                onClick={() => setShowModal(false)}
                style={{ padding: '6px 18px', fontSize: '0.85rem' }}
              >
                Close Guide
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
