type PracticeSuggestion = { advice: string; example?: string }

// Practice wording for the rubric. These examples do not describe patient facts.
const suggestions: Record<string, PracticeSuggestion> = {
  opening: {
    advice: 'Start with an open invitation and give the patient room to answer.',
    example: 'What would you like us to talk about today?',
  },
  clarification: {
    advice: 'When a statement is unclear, repeat the part you are unsure about and check its meaning.',
    example: 'When you say “[their words],” what do you mean by that?',
  },
  patient_perspective: {
    advice: 'Acknowledge the concern in the patient’s own words, then ask what worries them most.',
    example: 'That sounds worrying. What concerns you most about it?',
  },
  clear_language: {
    advice: 'Use everyday words and ask one question at a time. Explain any term you need to use.',
    example: 'Did you feel short of breath?',
  },
  patient_choice: {
    advice: 'Ask the patient what they would prefer and give them a chance to decline or ask questions.',
    example: 'Would you prefer to talk about this now or come back to it later?',
  },
  synthesis: {
    advice: 'Summarize the main concern and key details you established, then invite corrections.',
    example: 'Here’s what I heard: [main concern and key details]. Have I got that right, or is there anything you’d add?',
  },
  relevant_history: {
    advice: 'Ask about relevant previous conditions and connect any follow-up to the presenting concern.',
    example: 'Have you had anything like this before? What did you find out at the time?',
  },
  clinical_characterization: {
    advice: 'Ask separately about location, quality, and severity.',
    example: 'Where do you feel it? What does it feel like? How intense is it when it happens?',
  },
  clinical_timing: {
    advice: 'Ask about both the duration and the frequency of the episodes.',
    example: 'How long does it last each time? How often has it happened?',
  },
  clinical_radiation: {
    advice: 'Ask whether the discomfort spreads, and where if it does.',
    example: 'Does the discomfort stay in one spot, or does it move anywhere else? Where does it go?',
  },
  clinical_triggers_relief: {
    advice: 'Ask about what brings on the discomfort and what relieves it.',
    example: 'What brings it on? What helps it settle?',
  },
  clinical_associated_symptoms: {
    advice: 'Ask about other symptoms that occur with the discomfort and follow up on the patient’s answer.',
    example: 'What else do you notice when it happens? Do you feel short of breath at the same time?',
  },
  clinical_relevant_history: {
    advice: 'Cover previous cardiovascular problems and relevant risk history, including smoking where appropriate.',
    example: 'Have you ever been treated for a heart problem? Could you tell me about your smoking history?',
  },
  clinical_chest_discomfort: {
    advice: 'Ask what the discomfort feels like, then explore when it starts and how long it lasts.',
    example: 'Can you describe the discomfort? When did you first notice it, and how long does it last?',
  },
  clinical_breathlessness: {
    advice: 'Ask whether the patient feels short of breath and clarify when it happens.',
    example: 'Do you get short of breath when the discomfort comes on, or at other times too?',
  },
  clinical_reasoning: {
    advice: 'Link a tentative explanation to specific findings from the interview and state what remains uncertain.',
    example: 'One possibility is [working explanation], because you mentioned [specific finding]. I’d need more information to know for sure.',
  },
}

export function criterionPractice(id: string, fullCredit?: string): PracticeSuggestion {
  return suggestions[id] ?? {
    advice: fullCredit
      ? `Practise a question or response that demonstrates this full-credit behavior: ${fullCredit}`
      : 'Use the scoring guide to identify what full credit requires, then practise how you would demonstrate it.',
  }
}
