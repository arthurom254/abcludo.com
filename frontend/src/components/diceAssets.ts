// Every dice sprite, in order. Replace the PNGs in src/assets/dice to restyle the die.

import f01 from '../assets/dice/01.png';
import f02 from '../assets/dice/02.png';
import f03 from '../assets/dice/03.png';
import f04 from '../assets/dice/04.png';
import f05 from '../assets/dice/05.png';
import f06 from '../assets/dice/06.png';
import f07 from '../assets/dice/07.png';
import f08 from '../assets/dice/08.png';
import f09 from '../assets/dice/09.png';
import f10 from '../assets/dice/10.png';
import f11 from '../assets/dice/11.png';
import f12 from '../assets/dice/12.png';
import f13 from '../assets/dice/13.png';
import f14 from '../assets/dice/14.png';
import f15 from '../assets/dice/15.png';
import f16 from '../assets/dice/16.png';
import f17 from '../assets/dice/17.png';
import f18 from '../assets/dice/18.png';
import f19 from '../assets/dice/19.png';
import f20 from '../assets/dice/20.png';
import f21 from '../assets/dice/21.png';
import f22 from '../assets/dice/22.png';
import f23 from '../assets/dice/23.png';
import f24 from '../assets/dice/24.png';
import f25 from '../assets/dice/25.png';
import f26 from '../assets/dice/26.png';
import f27 from '../assets/dice/27.png';
import f28 from '../assets/dice/28.png';
import f29 from '../assets/dice/29.png';
import f30 from '../assets/dice/30.png';
import f31 from '../assets/dice/31.png';
import f32 from '../assets/dice/32.png';
import faceOne from '../assets/dice/diceOne.png';
import faceTwo from '../assets/dice/diceTwo.png';
import faceThree from '../assets/dice/diceThree.png';
import faceFour from '../assets/dice/diceFour.png';
import faceFive from '../assets/dice/diceFive.png';
import faceSix from '../assets/dice/diceSix.png';

/** The 32 tumbling frames, in order. */
export const DICE_FRAMES: string[] = [
  f01,
  f02,
  f03,
  f04,
  f05,
  f06,
  f07,
  f08,
  f09,
  f10,
  f11,
  f12,
  f13,
  f14,
  f15,
  f16,
  f17,
  f18,
  f19,
  f20,
  f21,
  f22,
  f23,
  f24,
  f25,
  f26,
  f27,
  f28,
  f29,
  f30,
  f31,
  f32,
];

/** Flat, face-on images shown once the die has settled. */
export const DICE_FACES: Record<1 | 2 | 3 | 4 | 5 | 6, string> = {
  1: faceOne,
  2: faceTwo,
  3: faceThree,
  4: faceFour,
  5: faceFive,
  6: faceSix,
};
