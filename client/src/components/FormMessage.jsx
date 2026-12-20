// the message of a form, in its line next to the button: an error in red or a confirmation in green.
// The line is always there, empty without a message, so the button does not move and screen readers read what comes in.
function FormMessage({ error, done, className = '' }) {
  return <p className={`form-error ${error ? 'field-error' : 'form-done'} ${className}`} role={error ? 'alert' : 'status'}>{error || done}</p>
}

export default FormMessage
