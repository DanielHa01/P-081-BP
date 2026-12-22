import logo from '@/shared/assets/LOGO-GSM.png';
import './header-brand.css';

export function HeaderBrand({ operator = false }: { operator?: boolean }) {
  return <>
    <span className="gsm-header-logo"><img src={logo} alt="" /></span>
    <span><strong>{operator ? 'GSM-08 Operator' : 'Green SM'}</strong>
      <small className="brand-caption">{operator ? 'Bảng điều khiển hỗ trợ' : 'Trợ lý đặt xe'}</small>
    </span>
  </>;
}
