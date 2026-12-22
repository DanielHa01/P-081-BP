import car from './oto.png';
import bike from './bike.png';

export function ServiceVehicleArt({ kind }: { kind: 'car' | 'bike' }) {
  return <img className="service-vehicle-art" src={kind === 'bike' ? bike : car}
    alt="" width={480} height={320} draggable={false} />;
}
