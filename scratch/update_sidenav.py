import os

sidenav_path = r'frontend/src/components/SideNav.jsx'
with open(sidenav_path, 'r', encoding='utf-8') as f:
    content = f.read().replace('\r\n', '\n')

old_import = """  ChevronLeft,
  ChevronRight
} from 'lucide-react';"""

new_import = """  ChevronLeft,
  ChevronRight,
  Code2
} from 'lucide-react';"""

old_nav = """const NAV_ITEMS = [
  { id: 'section-overview', label: 'Overview Metrics', icon: LayoutDashboard },
  { id: 'section-execution', label: 'Test Execution', icon: PlayCircle },
  { id: 'section-results', label: 'Results & Summary', icon: PieChart },
  { id: 'section-agents', label: 'IP Agents (12)', icon: Boxes },
  { id: 'section-ai', label: 'AI Root Cause', icon: Sparkles },
  { id: 'section-logs', label: 'Real-Time Logs', icon: Terminal },
];"""

new_nav = """const NAV_ITEMS = [
  { id: 'section-overview', label: 'Overview Metrics', icon: LayoutDashboard },
  { id: 'section-ide', label: 'Embedded IDE & Compiler', icon: Code2 },
  { id: 'section-execution', label: 'Test Execution', icon: PlayCircle },
  { id: 'section-results', label: 'Results & Summary', icon: PieChart },
  { id: 'section-agents', label: 'IP Agents (12)', icon: Boxes },
  { id: 'section-ai', label: 'AI Root Cause', icon: Sparkles },
  { id: 'section-logs', label: 'Real-Time Logs', icon: Terminal },
];"""

if old_import in content and old_nav in content:
    content = content.replace(old_import, new_import, 1)
    content = content.replace(old_nav, new_nav, 1)
    with open(sidenav_path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(content.replace('\n', '\r\n'))
    print("SUCCESS: Updated SideNav.jsx")
else:
    print("FAILED to find targets in SideNav.jsx")

