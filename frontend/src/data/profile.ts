/*
  The signed-in student, in one place.

  It was previously spelled out inline in ProfileModal's JSX, which was fine
  while the profile was only ever looked at. It is not fine now that the
  assistant fills forms from it: a name shown in one component and sent to the
  backend from another drifts apart the first time someone edits one of them.

  `profileFacts` is the only part the backend ever sees, and its keys are the
  backend's `KNOWN_FACT_KEYS`. Anything outside that list is refused server-side
  and returned in `ignored`, so this object can grow display fields freely
  without widening what gets sent.

  Demo data. A real deployment would populate this from whatever issues the
  session, and nothing below would change.
*/

export type StudentProfile = {
  fullName: string;
  email: string;
  /** Digits, as the backend stores them. "3rd year" normalises to this anyway. */
  year: string;
  branch: string;
  teamInterest: string;
  track: string;
  avatar: string;
  eventsAttended: number;
  skillBadges: number;
  elo: number;
};

export const STUDENT_PROFILE: StudentProfile = {
  fullName: "Alex Sharma",
  email: "alex.dev@campus.edu",
  year: "3",
  branch: "CSE",
  teamInterest: "AIML",
  track: "AI & Cloud Track",
  avatar:
    "https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=200&auto=format&fit=crop&q=80",
  eventsAttended: 12,
  skillBadges: 8,
  elo: 2140,
};

/** How the profile reads as one line, for the modal subtitle. */
export function profileSummary(profile: StudentProfile = STUDENT_PROFILE): string {
  return `${profile.email} • ${profile.branch} Year ${profile.year} • ${profile.track}`;
}

/**
 * The subset the assistant is allowed to know, keyed to the backend's fact keys.
 *
 * Sent once when a session opens. From there the slot machine treats it exactly
 * like something the user mentioned in conversation, which is why registration
 * can skip straight to confirmation instead of asking four questions it already
 * has answers to.
 */
export function profileFacts(
  profile: StudentProfile = STUDENT_PROFILE,
): Record<string, string> {
  return {
    full_name: profile.fullName,
    email: profile.email,
    year: profile.year,
    team_interest: profile.teamInterest,
  };
}
