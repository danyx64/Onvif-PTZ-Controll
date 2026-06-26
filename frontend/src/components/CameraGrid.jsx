import CameraCard from "./CameraCard.jsx";

export default function CameraGrid({
  cameras,
  settings,
  statuses,
  selectedId,
  onSelect,
  onPulsePTZ,
  onStopPTZ,
  onOpenSettings,
}) {
  if (!cameras.length) {
    return (
      <section className="empty-state">
        <h2>Nessuna camera attiva</h2>
        <p>Aggiungi o abilita una camera dalla pagina Telecamere.</p>
      </section>
    );
  }

  const countClass = `count-${Math.min(cameras.length, 4)}`;

  return (
    <section className={`camera-grid ${countClass}`}>
      {cameras.map((camera) => (
        <CameraCard
          key={camera.id}
          camera={camera}
          status={statuses[camera.id]}
          selected={selectedId === camera.id}
          showPTZ={settings.show_ptz_controls}
          defaultSize={settings.default_card_size}
          onSelect={() => onSelect(camera.id)}
          onPulsePTZ={(direction, duration) => onPulsePTZ(camera.id, direction, duration)}
          onStopPTZ={() => onStopPTZ(camera.id)}
          onOpenSettings={() => onOpenSettings(camera.id)}
        />
      ))}
    </section>
  );
}
