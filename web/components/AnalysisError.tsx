export function AnalysisError({ message }: { message: string | null }) {
    if (!message) {
        return null;
    }
    return( <p className="error" role="alert">{message}</p> );
}