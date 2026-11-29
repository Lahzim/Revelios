// Public surface of the avatar module. P4 imports only from here.
export { Avatar, preloadAvatar } from './Avatar'
export type { AvatarPatient, AvatarProps, AvatarStatus } from './Avatar'
export { AVATAR_MOODS, moodFromComfort, moodIntensity, toAvatarMood } from './moods'
export { getPersona } from './personas'
export type { AvatarMood } from './moods'
