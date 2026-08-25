export interface GDGEvent {
  id: string;
  title: string;
  category: "Hackathon" | "Workshop" | "Bootcamp" | "Contest" | "Speaker Session";
  track: "AI & Machine Learning" | "Cloud & DevOps" | "Web & Frontend" | "Mobile & Flutter" | "Cybersecurity" | "Design & Media" | "Competitive Programming";
  date: string;
  month: string;
  day: string;
  time: string;
  location: string;
  isOnline: boolean;
  registrationDeadline: string;
  status: "Upcoming" | "Completed";
  daysLeft: number;
  description: string;
  attendeesCount: number;
  maxCapacity: number;
  featured?: boolean;
  bannerImage?: string;
  speakers: { name: string; role: string; avatar: string; company: string }[];
  tags: string[];
  prizes?: string;
  registrationOpen: boolean;
  recordingUrl?: string;
  resourcesUrl?: string;
}

export interface NotableMover {
  id: string;
  code: string;
  name: string;
  track: string;
  category: "Hackathon" | "CP Contest" | "Solution Challenge" | "Open Source";
  points: number;
  momentum: number;
  riskLevel: "Low" | "Medium" | "High";
  valuationLabel: string;
  valuationValue: number;
  avatar: string;
  membersCount: number;
  leadMember: string;
  leadAvatar: string;
  description: string;
  topProject: string;
  repoUrl?: string;
  badge: string;
  rank: number;
}

export interface LeaderboardListing {
  id: string;
  rank: number;
  name: string;
  handle?: string;
  avatar: string;
  track: string;
  projectName?: string;
  score: number;
  prizeOrRating: string;
  change: number;
  isPositive: boolean;
  statusBadge: "Top 1%" | "Finalist" | "Active" | "Qualified" | "Grandmaster" | "Candidate Master";
  details: string;
  tags: string[];
  type: "hackathon" | "cp" | "project" | "chapter";
  members?: string[];
  techStack?: string[];
  githubUrl?: string;
  demoUrl?: string;
}

export interface GDGAchievement {
  id: string;
  title: string;
  source: string;
  timeAgo: string;
  category: "Global Win" | "Chapter Milestone" | "Cloud Certification" | "Hackathon Victory" | "Community Award";
  tag: string;
  impactLevel: "High Impact" | "Medium Impact" | "Community Impact";
  summary: string;
  image: string;
  readTime: string;
  link?: string;
}

export interface TeamMember {
  id: string;
  name: string;
  role: string;
  domain: "Core Leadership" | "AIML" | "Web Dev" | "App Dev" | "Cloud" | "Cybersecurity" | "Design" | "Faculty Advisor";
  avatar: string;
  bio: string;
  github?: string;
  linkedin?: string;
  twitter?: string;
  email: string;
  badges: string[];
}

export interface OpenSourceProject {
  id: string;
  name: string;
  track: string;
  description: string;
  stars: number;
  forks: number;
  lead: string;
  techStack: string[];
  repoUrl: string;
  status: "Active" | "Production" | "Beta";
}

export interface ClubRule {
  id: string;
  title: string;
  summary: string;
  details: string;
  iconType: "activity" | "alumni" | "switch" | "project";
}

export interface RecruitmentStep {
  step: number;
  title: string;
  duration: string;
  description: string;
}

export interface PartnerClub {
  name: string;
  shortName: string;
  description: string;
  collaboration: string;
  avatar: string;
}

// Complete Ground-Truth Club Knowledge Base
export const CLUB_KNOWLEDGE_BASE = {
  name: "GDG On Campus",
  foundedYear: 2022,
  membersCount: "150+ tech enthusiasts",
  tagline: "A vibrant student developer community bridging theory and industry-grade engineering.",
  description: "GDG On Campus is a community of 150+ tech enthusiasts founded in 2022. We organize high-impact workshops, hackathons, open-source sprints, and speaker sessions powered by Google technologies.",
  
  leadership: {
    president: {
      name: "Aditya Kumar",
      role: "President & Lead Organizer",
      email: "president@gdgoncampus.com",
      avatar: "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=200&auto=format&fit=crop&q=80",
      bio: "Overseeing chapter strategy, partnerships with Google Developer Relations, and campus-wide tech culture."
    },
    vp: {
      name: "Meera Joshi",
      role: "Vice President",
      email: "vp@gdgoncampus.com",
      avatar: "https://images.unsplash.com/photo-1580489944761-15a19d654956?w=200&auto=format&fit=crop&q=80",
      bio: "Managing cross-team operations, event logistics, hackathon judging panels, and community engagement."
    },
    techHead: {
      name: "Rohan Desai",
      role: "Tech Head & System Architect",
      email: "techhead@gdgoncampus.com",
      avatar: "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=200&auto=format&fit=crop&q=80",
      bio: "Guiding chapter open-source repositories, developer tooling, and technical assessment infrastructure."
    },
    generalEmail: "info@gdgoncampus.com"
  },

  domainTeams: [
    {
      id: "aiml",
      name: "AIML (Artificial Intelligence & Machine Learning)",
      lead: "Rahul Sharma",
      leadAvatar: "https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=200&auto=format&fit=crop&q=80",
      membersCount: 28,
      focus: "Gemini 2.5 API, Vertex AI, Deep Learning, Multi-Agent Systems & Solution Challenge AI Tracks.",
      topRepo: "MedPulse Gemini Agent"
    },
    {
      id: "web",
      name: "Web Dev (Frontend & Backend)",
      lead: "Priya Patel",
      leadAvatar: "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=200&auto=format&fit=crop&q=80",
      membersCount: 36,
      focus: "Next.js 15, React 19, TypeScript, Serverless APIs, Edge Caching & Modern Web Standards.",
      topRepo: "CampusBarter P2P Hub"
    },
    {
      id: "app",
      name: "App Dev (Mobile & Cross-Platform)",
      lead: "Arjun Mehta",
      leadAvatar: "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=200&auto=format&fit=crop&q=80",
      membersCount: 22,
      focus: "Flutter 3, Dart, Firebase, Android Jetpack Compose & Offline-First Mobile Architectures.",
      topRepo: "TransitFlow Campus Transit"
    },
    {
      id: "cloud",
      name: "Cloud & DevOps",
      lead: "Sneha Gupta",
      leadAvatar: "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=200&auto=format&fit=crop&q=80",
      membersCount: 30,
      focus: "Google Cloud Platform (GCP), Kubernetes (GKE), Docker, CI/CD, Terraform & Cloud Study Jams.",
      topRepo: "KubeSync Cloud Autoscaler"
    },
    {
      id: "cyber",
      name: "Cybersecurity",
      lead: "Vikram Singh",
      leadAvatar: "https://images.unsplash.com/photo-1570295999919-56ceb5ecca61?w=200&auto=format&fit=crop&q=80",
      membersCount: 18,
      focus: "Ethical Hacking, Capture The Flag (CTF), Vulnerability Assessment, Network & Cloud Security.",
      topRepo: "CyberSentinel Security Scanner"
    },
    {
      id: "design",
      name: "Design & UI/UX",
      lead: "Ananya Reddy",
      leadAvatar: "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=200&auto=format&fit=crop&q=80",
      membersCount: 16,
      focus: "Google Material Design 3, Figma Prototyping, Usability Audits, Brand Identity & Motion UI.",
      topRepo: "Material3 UI Component Library"
    }
  ],

  recruitment: {
    window: "Sept 1–15, 2025",
    eligibility: "1st to 3rd year undergraduate students across all engineering and computer science branches.",
    status: "Upcoming Annual Induction",
    pipeline: [
      {
        step: 1,
        title: "Application Form",
        duration: "Online Submission",
        description: "Submit personal background, interest track (AIML, Web, App, Cloud, Cyber, Design), and past project links."
      },
      {
        step: 2,
        title: "Technical Assessment",
        duration: "1 week",
        description: "Complete a domain-specific hands-on task (e.g. build a mini API, train a baseline classifier, or submit a Figma flow)."
      },
      {
        step: 3,
        title: "Interview Round",
        duration: "15 min",
        description: "Short interactive conversation with Domain Leads evaluating problem-solving mindset, curiosity, and team collaboration."
      },
      {
        step: 4,
        title: "Results Announcement",
        duration: "1 week",
        description: "Official results published via email and dashboard with onboarding cohorts and starter packs."
      },
      {
        step: 5,
        title: "Onboarding & Mentorship",
        duration: "2 weeks",
        description: "Intensive 2-week chapter bootcamps, git workspace setup, pairing with senior mentors, and first project assignment."
      }
    ]
  },

  rules: [
    {
      id: "rule-1",
      title: "Active Participation Requirement",
      summary: "Minimum 2 events / workshops per month",
      details: "Members must attend at least 2 chapter events, study jams, or code labs every month to maintain active good-standing status.",
      iconType: "activity" as const
    },
    {
      id: "rule-2",
      title: "Alumni Transition Status",
      summary: "Inactive for 2 consecutive months = Alumni status",
      details: "Members who miss activity for 2 consecutive months without prior sabbatical leave are transitioned to honorary Alumni status.",
      iconType: "alumni" as const
    },
    {
      id: "rule-3",
      title: "Team Switching Policy",
      summary: "Team switching permitted once per semester",
      details: "To encourage multidisciplinary exploration, members may formally switch their primary domain team (e.g., from Web Dev to AIML) once per semester during the transition window.",
      iconType: "switch" as const
    },
    {
      id: "rule-4",
      title: "Project Contribution Mandate",
      summary: "At least 1 project contribution per semester",
      details: "Every active member must contribute code, design, or documentation to at least 1 chapter open-source project or hackathon submission each semester.",
      iconType: "project" as const
    }
  ],

  achievements: [
    {
      id: "ach-1",
      title: "Best Community Award at DevFest 2024",
      category: "Community Award" as const,
      summary: "Honored with the prestigious 'Best Community Award' at DevFest 2024 among 100+ national chapters for exemplary student engagement, workshop cadence, and open-source impact.",
      source: "Google Developer Relations & DevFest 2024 Jury",
      timeAgo: "Annual DevFest",
      tag: "DevFest 2024 Winner",
      impactLevel: "High Impact" as const,
      image: "https://images.unsplash.com/photo-1515187029135-18ee286d815b?w=600&auto=format&fit=crop&q=80",
      readTime: "3 min read"
    },
    {
      id: "ach-2",
      title: "12 Open-Source Projects with 500+ GitHub Stars",
      category: "Chapter Milestone" as const,
      summary: "Chapter engineers have built and open-sourced 12 high-utility student and community tools, collectively garnering over 540 GitHub stars and 200+ forks worldwide.",
      source: "GDG GitHub Organization",
      timeAgo: "Chapter Milestone",
      tag: "500+ GitHub Stars",
      impactLevel: "High Impact" as const,
      image: "https://images.unsplash.com/photo-1555066931-4365d14bab8c?w=600&auto=format&fit=crop&q=80",
      readTime: "4 min read"
    },
    {
      id: "ach-3",
      title: "25+ Hands-on Technical Workshops Conducted in 2024–25",
      category: "Chapter Milestone" as const,
      summary: "Delivered 25+ comprehensive hands-on workshops across GenAI, Cloud, Flutter, Kubernetes, Cybersecurity, and Design, upskilling 1,500+ campus participants.",
      source: "Academic Year 2024–25 Annual Report",
      timeAgo: "2024-25 Season",
      tag: "25+ Workshops",
      impactLevel: "Community Impact" as const,
      image: "https://images.unsplash.com/photo-1531482615713-2afd69097998?w=600&auto=format&fit=crop&q=80",
      readTime: "2 min read"
    },
    {
      id: "ach-4",
      title: "Strategic Partnerships with 3 Premier College Clubs",
      category: "Community Award" as const,
      summary: "Co-hosting inter-disciplinary hackathons and research symposiums through joint MoUs with ACM Student Chapter, IEEE Student Branch, and Robotics & AI Guild.",
      source: "Campus Inter-Club Council",
      timeAgo: "Campus Alliances",
      tag: "3 Club Partnerships",
      impactLevel: "Community Impact" as const,
      image: "https://images.unsplash.com/photo-1522071820081-009f0129c71c?w=600&auto=format&fit=crop&q=80",
      readTime: "3 min read"
    }
  ],

  partnerClubs: [
    {
      name: "ACM Student Chapter",
      shortName: "ACM",
      description: "Premier computer science society focusing on algorithmic theory, research publications, and ICPC coding rounds.",
      collaboration: "Co-hosting HackFest 2025 and algorithmic competitive coding leagues.",
      avatar: "https://images.unsplash.com/photo-1517694712202-14dd9538aa97?w=150&auto=format&fit=crop&q=80"
    },
    {
      name: "IEEE Student Branch",
      shortName: "IEEE",
      description: "Global technical professional organization fostering hardware-software integration and IEEE conference papers.",
      collaboration: "Joint technical research mentorship and IoT/Robotics tracks.",
      avatar: "https://images.unsplash.com/photo-1518770660439-4636190af475?w=150&auto=format&fit=crop&q=80"
    },
    {
      name: "Robotics & AI Guild",
      shortName: "RAI Guild",
      description: "Student robotics lab building autonomous rovers, drones, and edge-AI computer vision models.",
      collaboration: "Autonomous navigation algorithms and CyberCTF hardware challenges.",
      avatar: "https://images.unsplash.com/photo-1485827404703-89b55fcc595e?w=150&auto=format&fit=crop&q=80"
    }
  ]
};

// 6 Official Chapter Events
export const GDG_EVENTS: GDGEvent[] = [
  {
    id: "evt-genai",
    title: "Intro to GenAI Workshop",
    category: "Workshop",
    track: "AI & Machine Learning",
    date: "Sept 15, 2025",
    month: "SEP",
    day: "15",
    time: "4:00 PM - 6:30 PM IST",
    location: "Main Auditorium & YouTube Live",
    isOnline: true,
    registrationDeadline: "2025-09-14T23:59:59",
    status: "Upcoming",
    daysLeft: 21,
    description: "Hands-on deep dive into Gemini 2.5 API, prompt engineering, multimodal reasoning, and building autonomous GenAI agents with Python and LangChain.",
    attendeesCount: 280,
    maxCapacity: 350,
    featured: true,
    prizes: "Google AI Developer Badges + Swag Kits",
    registrationOpen: true,
    tags: ["GenAI", "GeminiAPI", "Python", "LangChain"],
    speakers: [
      {
        name: "Rahul Sharma",
        role: "AIML Lead",
        avatar: "https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150&auto=format&fit=crop&q=80",
        company: "GDG On Campus"
      }
    ]
  },
  {
    id: "evt-cloud-jam",
    title: "Cloud Study Jam",
    category: "Bootcamp",
    track: "Cloud & DevOps",
    date: "Sept 20, 2025",
    month: "SEP",
    day: "20",
    time: "2:00 PM - 5:30 PM IST",
    location: "Tech Lab 3 & Google Meet",
    isOnline: true,
    registrationDeadline: "2025-09-19T18:00:00",
    status: "Upcoming",
    daysLeft: 26,
    description: "Unlock 30 days of free Qwiklabs access, complete Google Cloud skill badges on Vertex AI & Kubernetes (GKE), and earn official Google Cloud certifications.",
    attendeesCount: 310,
    maxCapacity: 400,
    prizes: "Google Cloud Hoodies & Certification Vouchers",
    registrationOpen: true,
    tags: ["GoogleCloud", "GKE", "Qwiklabs", "DevOps"],
    speakers: [
      {
        name: "Sneha Gupta",
        role: "Cloud Lead",
        avatar: "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=150&auto=format&fit=crop&q=80",
        company: "GDG On Campus"
      }
    ]
  },
  {
    id: "evt-design-bootcamp",
    title: "Design Thinking Bootcamp",
    category: "Workshop",
    track: "Design & Media",
    date: "Sept 25, 2025",
    month: "SEP",
    day: "25",
    time: "3:30 PM - 6:00 PM IST",
    location: "Design Studio (Room 204)",
    isOnline: false,
    registrationDeadline: "2025-09-24T20:00:00",
    status: "Upcoming",
    daysLeft: 31,
    description: "Master user-centric product architecture, Figma design systems, Google Material Design 3 guidelines, and rapid UI prototyping for hackathon success.",
    attendeesCount: 140,
    maxCapacity: 180,
    prizes: "Figma Pro Access & UI Design Books",
    registrationOpen: true,
    tags: ["UIUX", "Material3", "Figma", "DesignThinking"],
    speakers: [
      {
        name: "Ananya Reddy",
        role: "Design Lead",
        avatar: "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150&auto=format&fit=crop&q=80",
        company: "GDG On Campus"
      }
    ]
  },
  {
    id: "evt-hackfest",
    title: "HackFest 2025",
    category: "Hackathon",
    track: "Web & Frontend",
    date: "Oct 10, 2025",
    month: "OCT",
    day: "10",
    time: "9:00 AM - 9:00 PM IST (36 Hours)",
    location: "Campus Convention Centre & Discord",
    isOnline: false,
    registrationDeadline: "2025-10-05T23:59:59",
    status: "Upcoming",
    daysLeft: 46,
    description: "The flagship annual 36-hour campus hackathon! Build groundbreaking solutions across GenAI, Web3, Cloud Infrastructure, and Mobile. Mentored by top industry judges.",
    attendeesCount: 450,
    maxCapacity: 500,
    featured: true,
    prizes: "$5,000 Cash Pool + Google Swag Bags & Direct Interview Fast-track",
    registrationOpen: true,
    tags: ["HackFest2025", "Hackathon", "GoogleCloud", "Nextjs"],
    speakers: [
      {
        name: "Aditya Kumar",
        role: "President",
        avatar: "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150&auto=format&fit=crop&q=80",
        company: "GDG On Campus"
      },
      {
        name: "Priya Patel",
        role: "Web Dev Lead",
        avatar: "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=150&auto=format&fit=crop&q=80",
        company: "GDG On Campus"
      }
    ]
  },
  {
    id: "evt-cyber-ctf",
    title: "CyberCTF Challenge",
    category: "Contest",
    track: "Cybersecurity",
    date: "Nov 5, 2025",
    month: "NOV",
    day: "05",
    time: "6:00 PM - 11:00 PM IST",
    location: "Online (CyberArena CTFd Platform)",
    isOnline: true,
    registrationDeadline: "2025-11-04T12:00:00",
    status: "Upcoming",
    daysLeft: 72,
    description: "Compete in an intense jeopardy-style cybersecurity CTF featuring binary exploitation, cryptography, web security vulnerabilities, reverse engineering, and cloud forensics.",
    attendeesCount: 220,
    maxCapacity: 300,
    prizes: "Mechanical Keyboards + TryHackMe Subscriptions",
    registrationOpen: true,
    tags: ["Cybersecurity", "CTF", "EthicalHacking", "Forensics"],
    speakers: [
      {
        name: "Vikram Singh",
        role: "Cybersecurity Lead",
        avatar: "https://images.unsplash.com/photo-1570295999919-56ceb5ecca61?w=150&auto=format&fit=crop&q=80",
        company: "GDG On Campus"
      }
    ]
  },
  {
    id: "evt-flutter-fwd",
    title: "Flutter Forward",
    category: "Workshop",
    track: "Mobile & Flutter",
    date: "Aug 30, 2025",
    month: "AUG",
    day: "30",
    time: "3:00 PM - 5:30 PM IST",
    location: "Tech Lab 2 & Streamed on YouTube",
    isOnline: true,
    registrationDeadline: "2025-08-29T23:59:59",
    status: "Completed",
    daysLeft: 0,
    description: "Hands-on mobile code lab on Flutter 3.x, Dart 3 patterns, responsive layouts for tablets and web, and state management using Riverpod and Firebase.",
    attendeesCount: 195,
    maxCapacity: 200,
    prizes: "Flutter Developer Certificate",
    registrationOpen: false,
    recordingUrl: "https://youtube.com/watch?v=gdg-flutter-fwd",
    resourcesUrl: "https://github.com/gdg-campus/flutter-forward-lab",
    tags: ["Flutter", "Dart", "Firebase", "Riverpod"],
    speakers: [
      {
        name: "Arjun Mehta",
        role: "App Dev Lead",
        avatar: "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=150&auto=format&fit=crop&q=80",
        company: "GDG On Campus"
      }
    ]
  }
];

// Full Official Team Leadership & Domain Leads
export const TEAM_MEMBERS: TeamMember[] = [
  {
    id: "tm-president",
    name: "Aditya Kumar",
    role: "President",
    domain: "Core Leadership",
    avatar: "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=200&auto=format&fit=crop&q=80",
    bio: "Leading GDG On Campus with 150+ members. Passionate about AI developer ecosystems, cloud architectures, and student innovation.",
    github: "https://github.com/aditya-gdg",
    linkedin: "https://linkedin.com/in/aditya-kumar-gdg",
    email: "president@gdgoncampus.com",
    badges: ["President '24-26", "DevFest Winner", "Google Cloud Pro"]
  },
  {
    id: "tm-vp",
    name: "Meera Joshi",
    role: "Vice President",
    domain: "Core Leadership",
    avatar: "https://images.unsplash.com/photo-1580489944761-15a19d654956?w=200&auto=format&fit=crop&q=80",
    bio: "Directing chapter operations, event logistics, hackathon partnerships, and inter-club relations with ACM & IEEE.",
    github: "https://github.com/meera-gdg",
    linkedin: "https://linkedin.com/in/meera-joshi-gdg",
    email: "vp@gdgoncampus.com",
    badges: ["Vice President", "Community Lead", "Hackathon Mentor"]
  },
  {
    id: "tm-techhead",
    name: "Rohan Desai",
    role: "Tech Head",
    domain: "Core Leadership",
    avatar: "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=200&auto=format&fit=crop&q=80",
    bio: "Architecting chapter developer platforms, automated assessment systems, and open-source codebase standards.",
    github: "https://github.com/rohan-desai",
    linkedin: "https://linkedin.com/in/rohan-desai-gdg",
    email: "techhead@gdgoncampus.com",
    badges: ["Tech Head", "System Architect", "12+ OSS Repos"]
  },
  {
    id: "tm-aiml",
    name: "Rahul Sharma",
    role: "AIML Lead",
    domain: "AIML",
    avatar: "https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=200&auto=format&fit=crop&q=80",
    bio: "Leading 28 AI engineers exploring Gemini 2.5 Flash, Vertex AI, LangChain, and multi-agent systems.",
    github: "https://github.com/rahul-sharma-ai",
    linkedin: "https://linkedin.com/in/rahul-sharma-aiml",
    email: "rahul.aiml@gdgoncampus.com",
    badges: ["AIML Lead", "Gemini Specialist", "Vertex AI Certified"]
  },
  {
    id: "tm-web",
    name: "Priya Patel",
    role: "Web Dev Lead",
    domain: "Web Dev",
    avatar: "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=200&auto=format&fit=crop&q=80",
    bio: "Frontend architect guiding 36 developers across Next.js 15, React 19, TypeScript, and serverless applications.",
    github: "https://github.com/priya-patel-web",
    linkedin: "https://linkedin.com/in/priya-patel-dev",
    email: "priya.web@gdgoncampus.com",
    badges: ["Web Dev Lead", "React Architect", "Open Source Builder"]
  },
  {
    id: "tm-app",
    name: "Arjun Mehta",
    role: "App Dev Lead",
    domain: "App Dev",
    avatar: "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=200&auto=format&fit=crop&q=80",
    bio: "Mobile app developer specializing in Flutter 3, Dart, Firebase GeoFire, and Android Jetpack Compose.",
    github: "https://github.com/arjun-mehta-app",
    linkedin: "https://linkedin.com/in/arjun-mehta-flutter",
    email: "arjun.app@gdgoncampus.com",
    badges: ["App Dev Lead", "Flutter Specialist", "Firebase Pro"]
  },
  {
    id: "tm-cloud",
    name: "Sneha Gupta",
    role: "Cloud Lead",
    domain: "Cloud",
    avatar: "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=200&auto=format&fit=crop&q=80",
    bio: "Google Cloud certified engineer running Cloud Study Jams, GKE clusters, Docker containers, and CI/CD pipelines.",
    github: "https://github.com/sneha-gupta-cloud",
    linkedin: "https://linkedin.com/in/sneha-gupta-cloud",
    email: "sneha.cloud@gdgoncampus.com",
    badges: ["Cloud Lead", "GCP Associate", "Study Jam Mentor"]
  },
  {
    id: "tm-cyber",
    name: "Vikram Singh",
    role: "Cybersecurity Lead",
    domain: "Cybersecurity",
    avatar: "https://images.unsplash.com/photo-1570295999919-56ceb5ecca61?w=200&auto=format&fit=crop&q=80",
    bio: "CTF player & penetration tester mentoring students in vulnerability research, cryptanalysis, and network defense.",
    github: "https://github.com/vikram-singh-sec",
    linkedin: "https://linkedin.com/in/vikram-singh-cyber",
    email: "vikram.cyber@gdgoncampus.com",
    badges: ["Cyber Lead", "Top 1% TryHackMe", "CTF Master"]
  },
  {
    id: "tm-design",
    name: "Ananya Reddy",
    role: "Design Lead",
    domain: "Design",
    avatar: "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=200&auto=format&fit=crop&q=80",
    bio: "Product & UI/UX designer crafting Google Material 3 design systems, micro-animations, and visual brands.",
    linkedin: "https://linkedin.com/in/ananya-reddy-design",
    email: "ananya.design@gdgoncampus.com",
    badges: ["Design Lead", "Material 3 Master", "Figma Wizard"]
  },
  {
    id: "tm-advisor",
    name: "Dr. Rajesh Kulkarni",
    role: "Faculty Advisor & Mentor",
    domain: "Faculty Advisor",
    avatar: "https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?w=200&auto=format&fit=crop&q=80",
    bio: "Professor of Computer Science & AI Research Labs. Mentoring GDG research projects and campus initiatives.",
    email: "advisor.gdg@campus.edu",
    badges: ["PhD AI & ML", "IEEE Senior Member", "Academic Advisor"]
  }
];

// 12 Open-Source Projects (500+ GitHub Stars total)
export const OPEN_SOURCE_PROJECTS: OpenSourceProject[] = [
  {
    id: "oss-1",
    name: "MedPulse Gemini Agent",
    track: "AI & Machine Learning",
    description: "Multimodal healthcare triage and symptom analysis agent powered by Gemini 2.5 Flash and FastAPI.",
    stars: 114,
    forks: 42,
    lead: "Rahul Sharma",
    techStack: ["Gemini 2.5", "FastAPI", "React 19", "Cloud Run"],
    repoUrl: "https://github.com/gdg-campus/medpulse-agent",
    status: "Production"
  },
  {
    id: "oss-2",
    name: "CampusBarter P2P Hub",
    track: "Web & Frontend",
    description: "Decentralized campus marketplace for sharing textbooks, lab kits, and hardware sensors.",
    stars: 88,
    forks: 31,
    lead: "Priya Patel",
    techStack: ["Next.js 15", "TypeScript", "Cloud Spanner", "Tailwind"],
    repoUrl: "https://github.com/gdg-campus/campus-barter",
    status: "Production"
  },
  {
    id: "oss-3",
    name: "CyberSentinel Security Scanner",
    track: "Cybersecurity",
    description: "Automated vulnerability scanner for campus student web apps checking OWASP Top 10 vulnerabilities.",
    stars: 62,
    forks: 19,
    lead: "Vikram Singh",
    techStack: ["Python", "Docker", "AsyncIO", "Nmap"],
    repoUrl: "https://github.com/gdg-campus/cybersentinel",
    status: "Active"
  },
  {
    id: "oss-4",
    name: "KubeSync Cloud Autoscaler",
    track: "Cloud & DevOps",
    description: "Cost-optimized serverless autoscaler for Google Kubernetes Engine (GKE) clusters using ML load prediction.",
    stars: 57,
    forks: 24,
    lead: "Sneha Gupta",
    techStack: ["Go", "Kubernetes", "GCP", "Terraform"],
    repoUrl: "https://github.com/gdg-campus/kubesync",
    status: "Production"
  },
  {
    id: "oss-5",
    name: "TransitFlow Campus Transit",
    track: "Mobile & Flutter",
    description: "Real-time indoor campus transit tracking & classroom navigation app with Firebase GeoFire.",
    stars: 49,
    forks: 18,
    lead: "Arjun Mehta",
    techStack: ["Flutter 3", "Dart", "Firebase", "Google Maps"],
    repoUrl: "https://github.com/gdg-campus/transitflow",
    status: "Active"
  },
  {
    id: "oss-6",
    name: "Material3 UI Component Library",
    track: "Design & Media",
    description: "Tailwind and React accessible UI component system matching Google Material Design 3 standards.",
    stars: 41,
    forks: 15,
    lead: "Ananya Reddy",
    techStack: ["React", "TypeScript", "Tailwind CSS", "Figma Tokens"],
    repoUrl: "https://github.com/gdg-campus/material3-components",
    status: "Active"
  },
  {
    id: "oss-7",
    name: "CodeArena Algorithmic Tester",
    track: "Competitive Programming",
    description: "Automated test-case generator and time-complexity benchmarker for C++ algorithmic problems.",
    stars: 35,
    forks: 12,
    lead: "Rohan Desai",
    techStack: ["C++20", "Python", "CLI", "Docker"],
    repoUrl: "https://github.com/gdg-campus/code-arena",
    status: "Active"
  },
  {
    id: "oss-8",
    name: "GenAI Documentation Synthesizer",
    track: "AI & Machine Learning",
    description: "Generates interactive API documentation and code samples automatically from AST parsing and Gemini API.",
    stars: 29,
    forks: 9,
    lead: "Rahul Sharma",
    techStack: ["Gemini Pro", "Node.js", "TypeScript"],
    repoUrl: "https://github.com/gdg-campus/genai-docs-synth",
    status: "Beta"
  },
  {
    id: "oss-9",
    name: "EventPulse RSVP & Checkin Bot",
    track: "Web & Frontend",
    description: "QR-code instant event checkin and digital certificate distribution engine integrated with Telegram & Discord.",
    stars: 22,
    forks: 8,
    lead: "Priya Patel",
    techStack: ["Next.js", "FastAPI", "PostgreSQL", "QR Code"],
    repoUrl: "https://github.com/gdg-campus/event-pulse",
    status: "Production"
  },
  {
    id: "oss-10",
    name: "GCP Credit Tracker CLI",
    track: "Cloud & DevOps",
    description: "Command-line utility helping student hackathon teams track Google Cloud billing credits and prevent overages.",
    stars: 18,
    forks: 6,
    lead: "Sneha Gupta",
    techStack: ["Python", "Google Cloud SDK", "Rich CLI"],
    repoUrl: "https://github.com/gdg-campus/gcp-credit-tracker",
    status: "Active"
  },
  {
    id: "oss-11",
    name: "CTF Challenge Platform",
    track: "Cybersecurity",
    description: "Lightweight, containerized CTF challenge hosting engine with dynamic flag generation and scoreboard.",
    stars: 15,
    forks: 5,
    lead: "Vikram Singh",
    techStack: ["Docker Compose", "FastAPI", "Redis", "React"],
    repoUrl: "https://github.com/gdg-campus/ctf-platform",
    status: "Active"
  },
  {
    id: "oss-12",
    name: "GDG Flutter Starter Kit",
    track: "Mobile & Flutter",
    description: "Production-ready Flutter template with pre-configured authentication, Riverpod architecture, and Google Fonts.",
    stars: 12,
    forks: 7,
    lead: "Arjun Mehta",
    techStack: ["Flutter", "Riverpod", "Clean Architecture"],
    repoUrl: "https://github.com/gdg-campus/flutter-starter-kit",
    status: "Production"
  }
];

export const NOTABLE_MOVERS: NotableMover[] = [
  {
    id: "mover-1",
    code: "NEU",
    name: "NeuralForge (AIML)",
    track: "AI & Machine Learning",
    category: "Hackathon",
    points: 2450,
    momentum: 4.2,
    riskLevel: "Medium",
    valuationLabel: "Track Score",
    valuationValue: 98.4,
    avatar: "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=150&auto=format&fit=crop&q=80",
    membersCount: 4,
    leadMember: "Rahul Sharma",
    leadAvatar: "https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150&auto=format&fit=crop&q=80",
    description: "Leading the chapter AI innovation track with MedPulse Gemini Agent for rural clinic diagnostics.",
    topProject: "MedPulse Gemini Agent",
    repoUrl: "https://github.com/gdg-campus/medpulse-agent",
    badge: "Rank #1 • AI Track",
    rank: 1
  },
  {
    id: "mover-2",
    code: "BYT",
    name: "ByteCrafters (Web Dev)",
    track: "Web & Frontend",
    category: "Hackathon",
    points: 2180,
    momentum: 2.8,
    riskLevel: "Low",
    valuationLabel: "Track Score",
    valuationValue: 89.1,
    avatar: "https://images.unsplash.com/photo-1550745165-9bc0b252726f?w=150&auto=format&fit=crop&q=80",
    membersCount: 4,
    leadMember: "Priya Patel",
    leadAvatar: "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=150&auto=format&fit=crop&q=80",
    description: "Building CampusBarter P2P network with Next.js 15, WebSockets, and Cloud Spanner.",
    topProject: "CampusBarter Hub",
    repoUrl: "https://github.com/gdg-campus/campus-barter",
    badge: "Rank #2 • Web Track",
    rank: 2
  },
  {
    id: "mover-3",
    code: "SEC",
    name: "CyberSentinels",
    track: "Cybersecurity",
    category: "Open Source",
    points: 2050,
    momentum: 6.4,
    riskLevel: "High",
    valuationLabel: "CTF Rating",
    valuationValue: 93.2,
    avatar: "https://images.unsplash.com/photo-1526374965328-7f61d4dc18c5?w=150&auto=format&fit=crop&q=80",
    membersCount: 3,
    leadMember: "Vikram Singh",
    leadAvatar: "https://images.unsplash.com/photo-1570295999919-56ceb5ecca61?w=150&auto=format&fit=crop&q=80",
    description: "Automated campus web application vulnerability scanner and top CTF competition squad.",
    topProject: "CyberSentinel Security Scanner",
    repoUrl: "https://github.com/gdg-campus/cybersentinel",
    badge: "Rank #3 • Cyber Track",
    rank: 3
  },
  {
    id: "mover-4",
    code: "CLD",
    name: "CloudSync (Cloud & DevOps)",
    track: "Cloud & DevOps",
    category: "Hackathon",
    points: 1920,
    momentum: 5.5,
    riskLevel: "Low",
    valuationLabel: "Track Score",
    valuationValue: 90.3,
    avatar: "https://images.unsplash.com/photo-1451187580459-43490279c0fa?w=150&auto=format&fit=crop&q=80",
    membersCount: 4,
    leadMember: "Sneha Gupta",
    leadAvatar: "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=150&auto=format&fit=crop&q=80",
    description: "Zero-downtime microservice deployer with Google Kubernetes Engine, Terraform, and automated scaling.",
    topProject: "KubeSync Cloud Autoscaler",
    repoUrl: "https://github.com/gdg-campus/kubesync",
    badge: "Rank #4 • Cloud Track",
    rank: 4
  }
];

export const LEADERBOARD_LISTINGS: LeaderboardListing[] = [
  {
    id: "lead-1",
    rank: 1,
    name: "NeuralForge (MedPulse AI)",
    handle: "@team_neuralforge",
    avatar: "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=150&auto=format&fit=crop&q=80",
    track: "AI & Machine Learning",
    projectName: "MedPulse Gemini Agent",
    score: 2450,
    prizeOrRating: "$2,500 Grant",
    change: 2.1,
    isPositive: true,
    statusBadge: "Top 1%",
    details: "Built an autonomous medical triage assistant using Gemini 2.5 Flash and Vertex AI. 114 GitHub Stars.",
    tags: ["Gemini 2.5", "Vertex AI", "FastAPI", "React 19"],
    type: "hackathon",
    members: ["Rahul Sharma", "Aditya Kumar", "Pooja Hegde", "Zaid Khan"],
    techStack: ["Gemini Pro", "Python", "Cloud Run", "Tailwind CSS"],
    githubUrl: "https://github.com/gdg-campus/medpulse-agent"
  },
  {
    id: "lead-2",
    rank: 2,
    name: "ByteCrafters (CampusBarter)",
    handle: "@byte_crafters",
    avatar: "https://images.unsplash.com/photo-1550745165-9bc0b252726f?w=150&auto=format&fit=crop&q=80",
    track: "Web & Frontend",
    projectName: "Campus Peer-to-Peer Hub",
    score: 2180,
    prizeOrRating: "$1,200 Prize",
    change: 0.4,
    isPositive: true,
    statusBadge: "Finalist",
    details: "Interactive real-time student marketplace for textbooks, lab hardware, and notes. 88 GitHub Stars.",
    tags: ["Next.js 15", "WebSockets", "Cloud Spanner", "TypeScript"],
    type: "hackathon",
    members: ["Priya Patel", "Rohan Desai", "Kavya Nair"],
    techStack: ["Next.js 15", "Node.js", "Firebase", "Tailwind"],
    githubUrl: "https://github.com/gdg-campus/campus-barter"
  },
  {
    id: "lead-3",
    rank: 3,
    name: "CyberSentinels Scanner",
    handle: "@cybersentinels",
    avatar: "https://images.unsplash.com/photo-1526374965328-7f61d4dc18c5?w=150&auto=format&fit=crop&q=80",
    track: "Cybersecurity",
    projectName: "OWASP Vulnerability Audit",
    score: 2050,
    prizeOrRating: "Top Security Tool",
    change: 1.8,
    isPositive: true,
    statusBadge: "Grandmaster",
    details: "Automated vulnerability scanner protecting campus apps from injection and misconfigurations. 62 GitHub Stars.",
    tags: ["Python", "OWASP", "Docker", "Security"],
    type: "project",
    members: ["Vikram Singh", "Dhruv Verma", "Tanvi Saxena"],
    techStack: ["Python", "AsyncIO", "Nmap", "Docker"],
    githubUrl: "https://github.com/gdg-campus/cybersentinel"
  },
  {
    id: "lead-4",
    rank: 4,
    name: "CloudSync (KubeScale Auto)",
    handle: "@cloudsync_io",
    avatar: "https://images.unsplash.com/photo-1451187580459-43490279c0fa?w=150&auto=format&fit=crop&q=80",
    track: "Cloud & DevOps",
    projectName: "Serverless GKE Autoscaler",
    score: 1920,
    prizeOrRating: "Google Cloud Credits",
    change: 0.9,
    isPositive: true,
    statusBadge: "Qualified",
    details: "Automated cost optimizer for Google Kubernetes Engine using predictive machine learning. 57 GitHub Stars.",
    tags: ["Kubernetes", "GCP", "Terraform", "Go"],
    type: "hackathon",
    members: ["Sneha Gupta", "Manish Rao", "Aditya Kumar"],
    githubUrl: "https://github.com/gdg-campus/kubesync"
  },
  {
    id: "lead-5",
    rank: 5,
    name: "TransitFlow Campus Transit",
    handle: "@transitflow_app",
    avatar: "https://images.unsplash.com/photo-1512941937669-90a1b58e7e9c?w=150&auto=format&fit=crop&q=80",
    track: "Mobile & Flutter",
    projectName: "Smart Campus Transit & Map",
    score: 1789,
    prizeOrRating: "$800 Grant",
    change: 1.1,
    isPositive: true,
    statusBadge: "Active",
    details: "Live tracking of campus shuttles and indoor classroom navigation using Flutter 3 and Firebase. 49 GitHub Stars.",
    tags: ["Flutter", "Dart", "Google Maps", "Firebase"],
    type: "project",
    members: ["Arjun Mehta", "Isha Gujral", "Ananya Reddy"],
    githubUrl: "https://github.com/gdg-campus/transitflow"
  }
];

export const GDG_ACHIEVEMENTS: GDGAchievement[] = CLUB_KNOWLEDGE_BASE.achievements;

export const DEVBOT_PRESET_QUESTIONS = [
  {
    category: "Club Overview",
    title: "About GDG On Campus & Leadership",
    query: "Tell me about GDG On Campus, when it was founded, and who are the President, VP, and Tech Head?"
  },
  {
    category: "Recruitment",
    title: "How to join GDG? (Recruitment Process & Dates)",
    query: "What is the recruitment process, eligibility, and window for joining GDG On Campus?"
  },
  {
    category: "Club Rules",
    title: "Club Rules & Active Membership Policy",
    query: "What are the rules to stay an active member in GDG On Campus, and what causes alumni status?"
  },
  {
    category: "Events & Workshops",
    title: "Upcoming & Completed Chapter Events",
    query: "What events and workshops are scheduled for this semester, and which ones have already completed?"
  },
  {
    category: "Achievements & Open Source",
    title: "DevFest 2024 Award & Open-Source Projects",
    query: "What awards and open-source projects has GDG On Campus achieved?"
  }
];

export const CHAPTER_STATS = {
  activeMembers: "150+ Enthusiasts",
  eventsHosted: "25+ Workshops",
  hackathonsWon: "DevFest '24 Award",
  cloudCreditsDistributed: "$32,000+ GCP",
  activeProjects: "12 Open-Source Repos",
  ratingOverall: "500+ GitHub Stars"
};
