// Customer name/risk/compliance tags only make sense for KYC records - same
// name-based detection BranchDashboard's requiresCustomerName uses.
export function isKyc(transactionType: string): boolean {
  return transactionType.trim().toUpperCase().startsWith("KYC");
}
