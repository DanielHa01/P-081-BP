import type { MotionProps, Variants } from 'framer-motion';

// Movie Booking · src/components/home/HeroSlider.jsx
export const slideVariants: Variants = {
  enter: (dir: number) => ({
    opacity: 0,
    x: dir >= 0 ? 20 : -20,
    scale: 1.02,
  }),
  center: {
    opacity: 1,
    x: 0,
    scale: 1,
    transition: { duration: 0.32, ease: [0.16, 1, 0.3, 1] },
  },
  exit: (dir: number) => ({
    opacity: 0,
    x: dir >= 0 ? -14 : 14,
    scale: 1,
    transition: { duration: 0.18, ease: [0.16, 1, 0.3, 1] },
  }),
};

// Movie Booking · src/components/movies/MovieCarousel.jsx
export const carouselVariants: Variants = {
  initial: (dir: number) => ({
    x: dir === 0 ? 0 : dir > 0 ? 16 : -16,
    opacity: 0,
  }),
  animate: {
    x: 0,
    opacity: 1,
    transition: { duration: 0.25, ease: 'easeOut' },
  },
};

// Movie Booking · src/components/promotions/PromoHighlight.jsx
export const promoMotion = {
  initial: { opacity: 0, x: 16 },
  animate: { opacity: 1, x: 0 },
  exit: { opacity: 0, x: -12 },
  transition: { duration: 0.23, ease: 'easeOut' },
} satisfies MotionProps;

// Movie Booking · src/components/membership/MembershipDetail.jsx
export const panelMotion = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.24, ease: [0.22, 1, 0.36, 1] },
} satisfies MotionProps;

// Movie Booking · src/app/(public)/game/page.jsx
export const resultMotion = (idx: number) => ({
  initial: { opacity: 0, y: 14 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.25, ease: 'easeOut', delay: idx * 0.05 },
} satisfies MotionProps);

// Movie Booking · src/components/membership/MembershipHighlight.jsx
export const buttonPressMotion = {
  whileTap: { scale: 0.99 },
  transition: { type: 'spring', stiffness: 300, damping: 22 },
} satisfies MotionProps;

export const pressMotion = {
  ...buttonPressMotion,
  whileHover: { y: -2 },
} satisfies MotionProps;
