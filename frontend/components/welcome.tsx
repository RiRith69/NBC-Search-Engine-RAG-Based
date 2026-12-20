import {
  ArrowUpRight,
  Banknote,
  ChartNoAxesCombined,
  Droplets,
  Files,
} from "lucide-react";

const examples = [
  {
    icon: Droplets,
    name: "Liquidity",
    text: "What is the minimum liquidity coverage ratio required for banks?",
  },
  {
    icon: ChartNoAxesCombined,
    name: "Capital",
    text: "What are the capital adequacy requirements for commercial banks?",
  },
  {
    icon: Files,
    name: "Loans",
    text: "What are the regulations regarding loan classification?",
  },
  {
    icon: Banknote,
    name: "Reserves",
    text: "What are the requirements for maintaining minimum reserve balances?",
  },
];

function Pavilion() {
  return (
    <svg
      viewBox="0 0 330 110"
      aria-hidden
      className="pavilion"
      stroke="currentColor"
      strokeWidth="1.35"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    >
      <circle cx="190" cy="52" r="43" stroke="none" fill="var(--sun)" />
      <path
        opacity=".46"
        d="M30 62h25m6 0h18m-34 5h23m163-19h39m5 0h10m-26 5h18M81 37h29m-20-4h10"
      />
      <path d="M229 23q5-4 10 1 3-6 10-6m-4 16q4-3 7 0 2-4 7-4M105 19q5-2 8 2 4-4 9-3" />
      <path fill="var(--paper)" d="M65 95h200V74l-10-15H75L65 74z" />
      {[false, true].map((flipped) => (
        <g
          key={String(flipped)}
          transform={flipped ? "translate(330 0) scale(-1 1)" : undefined}
        >
          <path d="M53 96Q60 75 52 52m-3 44Q58 71 52 52m0 0q-10-13-24-1 14-4 24 1-19-1-20 14 9-12 20-14-10 5-7 17 0-8 7-17 9 4 12 13 1-11-12-13 10-7 21-3-12-10-21 3 6-13 14-16-14 1-14 16-4-15-17-16 13 6 17 16Z" />
          <path d="M20 95q3-7 11-4 3-8 10-6 0-8 11-1m5 5q7-6 13 1M7 96h69" />
          <path
            fill="var(--soft)"
            d="M64 73q5-3 9-14h69v14zM82 57l8-11h58v11z"
          />
          <path d="M64 73v3h71m-61-9h62m-58-5h55M82 57h62M88 53h54M71 76v19m59 0H66v-3h65" />
          {[77, 90, 103, 116].map((x) => (
            <path
              key={x}
              fill="var(--deco)"
              d={`M${x} 91v-9q3-6 6 0v9zm3 0v-8`}
            />
          ))}
          <path fill="var(--paper)" d="M86 72V57L100 38l15 19v15z" />
          <path
            fill="var(--soft)"
            d="M80 58q9-2 20-25 11 23 21 25l-12-2-9-13-9 13z"
          />
          <path d="M100 33v-7m-8 45V57l8-10 8 10v14m-11 0V59q3-7 6 0v12M77 72h49" />
          <path fill="var(--paper)" d="M123 96V61h42v35z" />
          <path d="M125 65h40m-40 3h40m-40 22h35m-38 3h37" />
          {[128, 140, 152].map((x) => (
            <path
              key={x}
              fill="var(--deco)"
              d={`M${x} 90V75q3-7 6 0v15zm3 0V76`}
            />
          ))}
        </g>
      ))}
      <path fill="var(--soft)" d="M112 60q11-3 17-18h72q6 15 17 18z" />
      <path d="M118 61h94M125 54h80m-74-8h68m-64-4 7-9h45l8 9M165 18V3" />
      <path fill="var(--paper)" d="M126 62Q153 43 165 12q12 31 39 50H126z" />
      <path d="M137 58q19-16 28-36 10 21 28 36zm10-3 18-24 18 24z" />
      <path d="M165 38q9 9 0 14-9-5 0-14zm0 6v8M122 63h86" />
      <path
        fill="var(--paper)"
        d="M160 94V76q5-11 10 0v18zm-19 4v-4h48v4zm-5 3v-3h58v3z"
      />
      <path d="M16 97h119m60 0h119m-261 5h58m-20 4h75m7 0h56m10-4h29m10 0h8" />
    </svg>
  );
}

export function Welcome({ onPick }: { onPick: (q: string) => void }) {
  return (
    <section className="welcome">
      <Pavilion />
      <h1>NBC Search Engine</h1>
      <p>Search and explore National Bank of Cambodia regulations.</p>
      <div className="examples">
        {examples.map(({ icon: Icon, name, text }) => (
          <button key={name} className="example" onClick={() => onPick(text)}>
            <span className="topic-icon">
              <Icon size={20} strokeWidth={1.8} />
            </span>
            <span>{text}</span>
            <ArrowUpRight size={16} className="example-arrow" />
          </button>
        ))}
      </div>
    </section>
  );
}
