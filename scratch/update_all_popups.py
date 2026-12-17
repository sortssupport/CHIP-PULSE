import os
import glob

popups = glob.glob(r'frontend/src/components/AgentPopup/*AgentPopup.jsx')
old_modal = """        {/* Detail Modal */}
        {expandedCard && (
          <DetailModal
            title={expandedCard.title}
            accentColor={expandedCard.color}
            data={expandedCard.data}
            renderFull={expandedCard.renderFull}
            onClose={() => setExpandedCard(null)}
          />
        )}"""

new_modal = """        {/* Detail Modal */}
        {expandedCard && (() => {
          let liveData = expandedCard.data;
          for (const stg of ['planning', 'execution', 'evaluation', 'results']) {
            if (socketState[stg]?.[expandedCard.cardId]?.data) {
              liveData = socketState[stg][expandedCard.cardId].data;
              break;
            }
          }
          return (
            <DetailModal
              title={expandedCard.title}
              accentColor={expandedCard.color}
              data={liveData}
              renderFull={expandedCard.renderFull}
              onClose={() => setExpandedCard(null)}
            />
          );
        })()}"""

count = 0
for p in popups:
    with open(p, 'r', encoding='utf-8') as f:
        content = f.read().replace('\r\n', '\n')
    if old_modal in content:
        content = content.replace(old_modal, new_modal, 1)
        with open(p, 'w', encoding='utf-8', newline='\r\n') as f:
            f.write(content.replace('\n', '\r\n'))
        count += 1
        print(f"Updated {os.path.basename(p)}")

print(f"Total popups updated: {count}")

