import { NativeModules } from "react-native";

import {
  AuditEvent,
  ConsentRecord,
  CopilotConfirmEntriesResponse,
  CopilotQueryResponse,
  CsvImportCommitResponse,
  CsvImportPreviewResponse,
  DailyBriefingResponse,
  DemoProfileSummary,
  DigitalTwinResponse,
  DocumentExtractionResponse,
  Earning,
  Expense,
  ExpenseType,
  FinancialTrendsResponse,
  GigWorkerBFSIBundle,
  GrievanceTicket,
  IncomeShockAnalysis,
  IncomeSource,
  NetEarningsSummary,
  Obligation,
  PayoutStatusResponse,
  ProposedEarningEntry,
  ProposedExpenseEntry,
  SafeToSpendResponse,
  SamplePartnerIncentive,
  SavingsGoal,
  ScamShieldAnalyzeResponse,
  ScenarioComparison,
  SummaryExportResponse,
  VoiceUtteranceResponse,
  WorkCategory,
  Worker,
  WorkerOnboardingResponse,
} from "../types/api";

function resolveApiBaseUrl(): string {
  if (process.env.EXPO_PUBLIC_API_BASE_URL) {
    return process.env.EXPO_PUBLIC_API_BASE_URL;
  }
  const scriptUrl: string | undefined = NativeModules?.SourceCode?.scriptURL;
  if (scriptUrl) {
    const match = scriptUrl.match(/^https?:\/\/([^/:]+)/);
    if (match && match[1]) {
      return `http://${match[1]}:8002/api/v1`;
    }
  }
  return "http://localhost:8002/api/v1";
}

export const API_BASE_URL = resolveApiBaseUrl();

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 8000);

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
    });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new Error(`Request timed out connecting to ${API_BASE_URL}`);
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`API ${response.status}: ${detail}`);
  }
  return (await response.json()) as T;
}

export const shiftShieldApi = {
  listDemoProfiles(): Promise<DemoProfileSummary[]> {
    return request<DemoProfileSummary[]>("/demo/profiles");
  },

  onboardWorker(payload: {
    name: string;
    external_auth_id: string;
    preferred_language: string;
    categories: Array<{ category: WorkCategory; description?: string }>;
  }): Promise<WorkerOnboardingResponse> {
    return request<WorkerOnboardingResponse>("/workers", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  createSource(
    token: string,
    payload: {
      source_name: string;
      work_category: WorkCategory;
      connection_type?: string;
    }
  ): Promise<IncomeSource> {
    return request<IncomeSource>(
      "/sources",
      {
        method: "POST",
        body: JSON.stringify({
          connection_type: "manual",
          ...payload,
        }),
      },
      token
    );
  },

  createObligation(
    token: string,
    payload: {
      title: string;
      category: string;
      amount: string;
      due_date: string;
      is_essential: boolean;
    }
  ): Promise<Obligation> {
    return request<Obligation>(
      "/obligations",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          frequency: "monthly",
          ...payload,
        }),
      },
      token
    );
  },

  deleteObligation(token: string, obligationId: string): Promise<void> {
    return request<void>(
      `/obligations/${obligationId}`,
      { method: "DELETE" },
      token
    );
  },

  createReserve(
    token: string,
    payload: {
      goal_name: string;
      target_amount: string;
      current_amount?: string;
    }
  ): Promise<SavingsGoal> {
    return request<SavingsGoal>(
      "/reserves",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          current_amount: "0.00",
          ...payload,
        }),
      },
      token
    );
  },

  getNetEarningsSummary(token: string): Promise<NetEarningsSummary> {
    return request<NetEarningsSummary>("/summary/net-earnings", {}, token);
  },

  listSources(token: string): Promise<IncomeSource[]> {
    return request<IncomeSource[]>("/sources", {}, token);
  },

  listEarnings(token: string): Promise<Earning[]> {
    return request<Earning[]>("/earnings", {}, token);
  },

  createEarning(
    token: string,
    payload: {
      source_id: string;
      gross_amount: string;
      incentive_amount?: string;
      tip_amount?: string;
      deduction_amount?: string;
      currency?: string;
      earned_at: string;
      notes?: string;
    }
  ): Promise<Earning> {
    return request<Earning>(
      "/earnings",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          verification_status: "manual",
          data_provenance: "manual",
          ...payload,
        }),
      },
      token
    );
  },

  listExpenses(token: string): Promise<Expense[]> {
    return request<Expense[]>("/expenses", {}, token);
  },

  createExpense(
    token: string,
    payload: {
      category: string;
      amount: string;
      expense_type: ExpenseType;
      spent_at: string;
      description?: string;
    }
  ): Promise<Expense> {
    return request<Expense>(
      "/expenses",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          source: "manual",
          data_provenance: "manual",
          ...payload,
        }),
      },
      token
    );
  },

  listObligations(token: string): Promise<Obligation[]> {
    return request<Obligation[]>("/obligations", {}, token);
  },

  listReserves(token: string): Promise<SavingsGoal[]> {
    return request<SavingsGoal[]>("/reserves", {}, token);
  },

  updateObligationStatus(
    token: string,
    obligationId: string,
    status: "upcoming" | "paid"
  ): Promise<Obligation> {
    return request<Obligation>(
      `/obligations/${obligationId}`,
      {
        method: "PATCH",
        body: JSON.stringify({ status }),
      },
      token
    );
  },

  calculateSafeToSpend(
    token: string,
    payload: {
      available_funds: string;
      expected_income: string;
      period_days?: number;
    }
  ): Promise<SafeToSpendResponse> {
    return request<SafeToSpendResponse>(
      "/summary/safe-to-spend",
      {
        method: "POST",
        body: JSON.stringify({
          available_funds_provenance: "manual",
          expected_income_provenance: "estimated",
          period_days: payload.period_days ?? 7,
          currency: "INR",
          ...payload,
        }),
      },
      token
    );
  },

  previewCsvImport(
    token: string,
    sourceId: string,
    csvContent: string
  ): Promise<CsvImportPreviewResponse> {
    return request<CsvImportPreviewResponse>(
      "/earnings/import/preview",
      {
        method: "POST",
        body: JSON.stringify({
          source_id: sourceId,
          csv_content: csvContent,
          default_currency: "INR",
        }),
      },
      token
    );
  },

  commitCsvImport(
    token: string,
    sourceId: string,
    csvContent: string
  ): Promise<CsvImportCommitResponse> {
    return request<CsvImportCommitResponse>(
      "/earnings/import/commit",
      {
        method: "POST",
        body: JSON.stringify({
          source_id: sourceId,
          csv_content: csvContent,
          default_currency: "INR",
          confirmed: true,
        }),
      },
      token
    );
  },

  analyzeIncomeShock(token: string): Promise<IncomeShockAnalysis> {
    return request<IncomeShockAnalysis>(
      "/income-shock/analyze",
      {
        method: "POST",
        body: JSON.stringify({}),
      },
      token
    );
  },

  dismissShockAlert(token: string, alertId: string): Promise<void> {
    return request<void>(
      `/income-shock/alerts/${alertId}/dismiss`,
      { method: "PATCH" },
      token
    );
  },

  getFinancialTrends(token: string, days = 21): Promise<FinancialTrendsResponse> {
    return request<FinancialTrendsResponse>(
      `/summary/trends?days=${days}`,
      {},
      token
    );
  },

  exportSummary(token: string): Promise<SummaryExportResponse> {
    return request<SummaryExportResponse>("/summary/export", {}, token);
  },

  getDailyBriefing(token: string): Promise<DailyBriefingResponse> {
    return request<DailyBriefingResponse>("/briefing/daily", {}, token);
  },

  simulateDigitalTwin(
    token: string,
    payload: {
      opening_available_cash: string;
      horizon_days?: number;
      fuel_cost_change_pct?: string;
      days_off?: number;
      repair_expense?: string;
      delayed_payout_amount?: string;
      payout_delay_days?: number;
      new_recurring_expense?: string;
    }
  ): Promise<DigitalTwinResponse> {
    return request<DigitalTwinResponse>(
      "/digital-twin/simulate",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          horizon_days: 30,
          ...payload,
        }),
      },
      token
    );
  },

  updateWorkerPreferences(
    token: string,
    payload: { shock_drop_threshold_pct?: string; obligation_horizon_days?: number }
  ): Promise<Worker> {
    return request<Worker>(
      "/workers/me/preferences",
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      },
      token
    );
  },

  simulateScenario(
    token: string,
    payload: {
      scenario_type?: string;
      available_cash: string;
      baseline_expected_income: string;
      period_days?: number;
      income_drop_pct?: string;
      days_off?: number;
      unexpected_expense?: string;
      delayed_payout_amount?: string;
    }
  ): Promise<ScenarioComparison> {
    return request<ScenarioComparison>(
      "/scenarios/simulate",
      {
        method: "POST",
        body: JSON.stringify({
          scenario_type: payload.scenario_type ?? "custom",
          currency: "INR",
          persist_run: true,
          ...payload,
        }),
      },
      token
    );
  },

  queryCopilot(
    token: string,
    payload: {
      message: string;
      language?: string;
      available_cash?: string;
      expected_income?: string;
    }
  ): Promise<CopilotQueryResponse> {
    return request<CopilotQueryResponse>(
      "/copilot/query",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    );
  },

  confirmCopilotEntries(
    token: string,
    payload: {
      confirmed: boolean;
      earnings: ProposedEarningEntry[];
      expenses: ProposedExpenseEntry[];
    }
  ): Promise<CopilotConfirmEntriesResponse> {
    return request<CopilotConfirmEntriesResponse>(
      "/copilot/confirm-entries",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    );
  },

  sendVoiceTranscript(
    token: string,
    payload: {
      transcript_text: string;
      language_hint?: string;
      available_cash?: string;
      expected_income?: string;
    }
  ): Promise<VoiceUtteranceResponse> {
    return request<VoiceUtteranceResponse>(
      "/voice/utterance",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    );
  },

  analyzeScamMessage(
    token: string,
    messageText: string
  ): Promise<ScamShieldAnalyzeResponse> {
    return request<ScamShieldAnalyzeResponse>(
      "/scamshield/analyze",
      {
        method: "POST",
        body: JSON.stringify({ message_text: messageText }),
      },
      token
    );
  },

  listConsents(token: string): Promise<ConsentRecord[]> {
    return request<ConsentRecord[]>("/consent", {}, token);
  },

  revokeConsent(token: string, consentId: string): Promise<ConsentRecord> {
    return request<ConsentRecord>(
      `/consent/${consentId}/revoke`,
      { method: "POST" },
      token
    );
  },

  grantConsent(token: string, consentId: string): Promise<ConsentRecord> {
    return request<ConsentRecord>(
      `/consent/${consentId}/grant`,
      { method: "POST" },
      token
    );
  },

  listAuditEvents(token: string): Promise<AuditEvent[]> {
    return request<AuditEvent[]>("/audit/events", {}, token);
  },

  getBfsiBundle(token: string): Promise<GigWorkerBFSIBundle> {
    return request<GigWorkerBFSIBundle>("/trust/bfsi-bundle", {}, token);
  },

  listGrievances(token: string): Promise<GrievanceTicket[]> {
    return request<GrievanceTicket[]>("/trust/grievances", {}, token);
  },

  fileGrievance(
    token: string,
    payload: {
      category: string;
      subject: string;
      description: string;
      disputed_amount?: string;
      provider_reference?: string;
    }
  ): Promise<GrievanceTicket> {
    return request<GrievanceTicket>(
      "/trust/grievances",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    );
  },

  resolveGrievance(token: string, ticketId: string): Promise<GrievanceTicket> {
    return request<GrievanceTicket>(
      `/trust/grievances/${ticketId}/resolve`,
      { method: "POST" },
      token
    );
  },

  listSampleIncentives(token: string): Promise<SamplePartnerIncentive[]> {
    return request<SamplePartnerIncentive[]>(
      "/integrations/paytm/sample-incentives",
      {},
      token
    );
  },

  createSandboxPayout(
    token: string,
    payload: { incentive_id: string; amount: string; user_confirmed: boolean }
  ): Promise<PayoutStatusResponse> {
    return request<PayoutStatusResponse>(
      "/integrations/paytm/payouts",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          simulate_failure: false,
          ...payload,
        }),
      },
      token
    );
  },

  async extractDocument(
    token: string,
    payload: {
      documentType: "receipt" | "earnings_screenshot";
      documentText?: string;
      fileUri?: string;
      fileName?: string;
      mimeType?: string;
      webFile?: Blob;
    }
  ): Promise<DocumentExtractionResponse> {
    const formData = new FormData();
    formData.append("document_type", payload.documentType);
    if (payload.documentText) {
      formData.append("document_text", payload.documentText);
    }
    if (payload.webFile) {
      formData.append("file", payload.webFile, payload.fileName || "document.jpg");
    } else if (payload.fileUri) {
      formData.append("file", {
        uri: payload.fileUri,
        name: payload.fileName || "document.jpg",
        type: payload.mimeType || "image/jpeg",
      } as unknown as Blob);
    }

    const resp = await fetch(`${API_BASE_URL}/extract/document`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: formData,
    });
    if (!resp.ok) {
      const detail = await resp.text();
      throw new Error(`API ${resp.status}: ${detail}`);
    }
    return (await resp.json()) as DocumentExtractionResponse;
  },

  async sendVoiceAudio(
    token: string,
    payload: {
      fileUri?: string;
      fileName?: string;
      mimeType?: string;
      webFile?: Blob;
      language_hint?: string;
      available_cash?: string;
      expected_income?: string;
    }
  ): Promise<VoiceUtteranceResponse> {
    const formData = new FormData();
    if (payload.language_hint) {
      formData.append("language_hint", payload.language_hint);
    }
    if (payload.available_cash) {
      formData.append("available_cash", payload.available_cash);
    }
    if (payload.expected_income) {
      formData.append("expected_income", payload.expected_income);
    }
    if (payload.webFile) {
      formData.append("file", payload.webFile, payload.fileName || "voice.webm");
    } else if (payload.fileUri) {
      formData.append("file", {
        uri: payload.fileUri,
        name: payload.fileName || "voice.webm",
        type: payload.mimeType || "audio/webm",
      } as unknown as Blob);
    }

    const resp = await fetch(`${API_BASE_URL}/voice/audio`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: formData,
    });
    if (!resp.ok) {
      const detail = await resp.text();
      throw new Error(`API ${resp.status}: ${detail}`);
    }
    return (await resp.json()) as VoiceUtteranceResponse;
  },
};
