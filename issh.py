# a SSHClient_auth_interactive class is defined to support two-factor authentication with SSH
# inherit from paramiko.client.SSHClient

import paramiko

from binascii import hexlify
import getpass
import inspect
import os
import socket
import warnings
from errno import ECONNREFUSED, EHOSTUNREACH

from paramiko.agent import Agent
from paramiko.common import DEBUG
from paramiko.config import SSH_PORT
from paramiko.dsskey import DSSKey
from paramiko.ecdsakey import ECDSAKey
from paramiko.ed25519key import Ed25519Key
from paramiko.hostkeys import HostKeys
from paramiko.rsakey import RSAKey
from paramiko.ssh_exception import (
    SSHException,
    BadHostKeyException,
    NoValidConnectionsError,
)
from paramiko.transport import Transport
from paramiko.util import ClosingContextManager

class SSHClient_auth_interactive(paramiko.client.SSHClient):
    def connect(
        self,
        hostname,
        port=SSH_PORT,
        username=None,
        password=None,
        pkey=None,
        key_filename=None,
        timeout=None,
        allow_agent=True,
        look_for_keys=True,
        compress=False,
        sock=None,
        gss_auth=False,
        gss_kex=False,
        gss_deleg_creds=True,
        gss_host=None,
        banner_timeout=None,
        auth_timeout=None,
        channel_timeout=None,
        gss_trust_dns=True,
        passphrase=None,
        disabled_algorithms=None,
        transport_factory=None,
        auth_strategy=None,
        otp=None,
    ):
        """
        Connect to an SSH server and authenticate to it.  The server's host key
        is checked against the system host keys (see `load_system_host_keys`)
        and any local host keys (`load_host_keys`).  If the server's hostname
        is not found in either set of host keys, the missing host key policy
        is used (see `set_missing_host_key_policy`).  The default policy is
        to reject the key and raise an `.SSHException`.

        Authentication is attempted in the following order of priority:

            - The ``pkey`` or ``key_filename`` passed in (if any)

              - ``key_filename`` may contain OpenSSH public certificate paths
                as well as regular private-key paths; when files ending in
                ``-cert.pub`` are found, they are assumed to match a private
                key, and both components will be loaded. (The private key
                itself does *not* need to be listed in ``key_filename`` for
                this to occur - *just* the certificate.)

            - Any key we can find through an SSH agent
            - Any "id_rsa", "id_dsa" or "id_ecdsa" key discoverable in
              ``~/.ssh/``

              - When OpenSSH-style public certificates exist that match an
                existing such private key (so e.g. one has ``id_rsa`` and
                ``id_rsa-cert.pub``) the certificate will be loaded alongside
                the private key and used for authentication.

            - Plain username/password auth, if a password was given

        If a private key requires a password to unlock it, and a password is
        passed in, that password will be used to attempt to unlock the key.

        :param str hostname: the server to connect to
        :param int port: the server port to connect to
        :param str username:
            the username to authenticate as (defaults to the current local
            username)
        :param str password:
            Used for password authentication; is also used for private key
            decryption if ``passphrase`` is not given.
        :param str passphrase:
            Used for decrypting private keys.
        :param .PKey pkey: an optional private key to use for authentication
        :param str key_filename:
            the filename, or list of filenames, of optional private key(s)
            and/or certs to try for authentication
        :param float timeout:
            an optional timeout (in seconds) for the TCP connect
        :param bool allow_agent:
            set to False to disable connecting to the SSH agent
        :param bool look_for_keys:
            set to False to disable searching for discoverable private key
            files in ``~/.ssh/``
        :param bool compress: set to True to turn on compression
        :param socket sock:
            an open socket or socket-like object (such as a `.Channel`) to use
            for communication to the target host
        :param bool gss_auth:
            ``True`` if you want to use GSS-API authentication
        :param bool gss_kex:
            Perform GSS-API Key Exchange and user authentication
        :param bool gss_deleg_creds: Delegate GSS-API client credentials or not
        :param str gss_host:
            The targets name in the kerberos database. default: hostname
        :param bool gss_trust_dns:
            Indicates whether or not the DNS is trusted to securely
            canonicalize the name of the host being connected to (default
            ``True``).
        :param float banner_timeout: an optional timeout (in seconds) to wait
            for the SSH banner to be presented.
        :param float auth_timeout: an optional timeout (in seconds) to wait for
            an authentication response.
        :param float channel_timeout: an optional timeout (in seconds) to wait
             for a channel open response.
        :param dict disabled_algorithms:
            an optional dict passed directly to `.Transport` and its keyword
            argument of the same name.
        :param transport_factory:
            an optional callable which is handed a subset of the constructor
            arguments (primarily those related to the socket, GSS
            functionality, and algorithm selection) and generates a
            `.Transport` instance to be used by this client. Defaults to
            `.Transport.__init__`.
        :param auth_strategy:
            an optional instance of `.AuthStrategy`, triggering use of this
            newer authentication mechanism instead of SSHClient's legacy auth
            method.

            .. warning::
                This parameter is **incompatible** with all other
                authentication-related parameters (such as, but not limited to,
                ``password``, ``key_filename`` and ``allow_agent``) and will
                trigger an exception if given alongside them.

        :returns:
            `.AuthResult` if ``auth_strategy`` is non-``None``; otherwise,
            returns ``None``.

        :raises BadHostKeyException:
            if the server's host key could not be verified.
        :raises AuthenticationException:
            if authentication failed.
        :raises UnableToAuthenticate:
            if authentication failed (when ``auth_strategy`` is non-``None``;
            and note that this is a subclass of ``AuthenticationException``).
        :raises socket.error:
            if a socket error (other than connection-refused or
            host-unreachable) occurred while connecting.
        :raises NoValidConnectionsError:
            if all valid connection targets for the requested hostname (eg IPv4
            and IPv6) yielded connection-refused or host-unreachable socket
            errors.
        :raises SSHException:
            if there was any other error connecting or establishing an SSH
            session.

        .. versionchanged:: 1.15
            Added the ``banner_timeout``, ``gss_auth``, ``gss_kex``,
            ``gss_deleg_creds`` and ``gss_host`` arguments.
        .. versionchanged:: 2.3
            Added the ``gss_trust_dns`` argument.
        .. versionchanged:: 2.4
            Added the ``passphrase`` argument.
        .. versionchanged:: 2.6
            Added the ``disabled_algorithms`` argument.
        .. versionchanged:: 2.12
            Added the ``transport_factory`` argument.
        .. versionchanged:: 3.2
            Added the ``auth_strategy`` argument.
        """
        if not sock:
            errors = {}
            # Try multiple possible address families (e.g. IPv4 vs IPv6)
            to_try = list(self._families_and_addresses(hostname, port))
            for af, addr in to_try:
                try:
                    sock = socket.socket(af, socket.SOCK_STREAM)
                    if timeout is not None:
                        try:
                            sock.settimeout(timeout)
                        except:
                            pass
                    sock.connect(addr)
                    # Break out of the loop on success
                    break
                except socket.error as e:
                    # As mentioned in socket docs it is better
                    # to close sockets explicitly
                    if sock:
                        sock.close()
                    # Raise anything that isn't a straight up connection error
                    # (such as a resolution error)
                    if e.errno not in (ECONNREFUSED, EHOSTUNREACH):
                        raise
                    # Capture anything else so we know how the run looks once
                    # iteration is complete. Retain info about which attempt
                    # this was.
                    errors[addr] = e

            # Make sure we explode usefully if no address family attempts
            # succeeded. We've no way of knowing which error is the "right"
            # one, so we construct a hybrid exception containing all the real
            # ones, of a subclass that client code should still be watching for
            # (socket.error)
            if len(errors) == len(to_try):
                raise NoValidConnectionsError(errors)

        if transport_factory is None:
            transport_factory = Transport
        t = self._transport = transport_factory(
            sock,
            gss_kex=gss_kex,
            gss_deleg_creds=gss_deleg_creds,
            disabled_algorithms=disabled_algorithms,
        )
        t.use_compression(compress=compress)
        t.set_gss_host(
            # t.hostname may be None, but GSS-API requires a target name.
            # Therefore use hostname as fallback.
            gss_host=gss_host or hostname,
            trust_dns=gss_trust_dns,
            gssapi_requested=gss_auth or gss_kex,
        )
        if self._log_channel is not None:
            t.set_log_channel(self._log_channel)
        if banner_timeout is not None:
            t.banner_timeout = banner_timeout
        if auth_timeout is not None:
            t.auth_timeout = auth_timeout
        if channel_timeout is not None:
            t.channel_timeout = channel_timeout

        if port == SSH_PORT:
            server_hostkey_name = hostname
        else:
            server_hostkey_name = "[{}]:{}".format(hostname, port)
        our_server_keys = None

        our_server_keys = self._system_host_keys.get(server_hostkey_name)
        if our_server_keys is None:
            our_server_keys = self._host_keys.get(server_hostkey_name)
        if our_server_keys is not None:
            keytype = our_server_keys.keys()[0]
            sec_opts = t.get_security_options()
            other_types = [x for x in sec_opts.key_types if x != keytype]
            sec_opts.key_types = [keytype] + other_types

        t.start_client(timeout=timeout)

        # If GSS-API Key Exchange is performed we are not required to check the
        # host key, because the host is authenticated via GSS-API / SSPI as
        # well as our client.
        if not self._transport.gss_kex_used:
            server_key = t.get_remote_server_key()
            if our_server_keys is None:
                # will raise exception if the key is rejected
                self._policy.missing_host_key(
                    self, server_hostkey_name, server_key
                )
            else:
                our_key = our_server_keys.get(server_key.get_name())
                if our_key != server_key:
                    if our_key is None:
                        our_key = list(our_server_keys.values())[0]
                    raise BadHostKeyException(hostname, server_key, our_key)

        if username is None:
            username = getpass.getuser()

        # New auth flow!
        if auth_strategy is not None:
            return auth_strategy.authenticate(transport=t)

        # Old auth flow!
        if key_filename is None:
            key_filenames = []
        elif isinstance(key_filename, str):
            key_filenames = [key_filename]
        else:
            key_filenames = key_filename

        self._auth(
            username,
            password,
            pkey,
            key_filenames,
            allow_agent,
            look_for_keys,
            gss_auth,
            gss_kex,
            gss_deleg_creds,
            t.gss_host,
            passphrase,
            otp,
        )

    def _auth(
            self,
            username,
            password,
            pkey,
            key_filenames,
            allow_agent,
            look_for_keys,
            gss_auth,
            gss_kex,
            gss_deleg_creds,
            gss_host,
            passphrase,
            otp,
        ):
            """
            Try, in order:
    
                - The key(s) passed in, if one was passed in.
                - Any key we can find through an SSH agent (if allowed).
                - Any "id_rsa", "id_dsa" or "id_ecdsa" key discoverable in ~/.ssh/
                  (if allowed).
                - Plain username/password auth, if a password was given.
    
            (The password might be needed to unlock a private key [if 'passphrase'
            isn't also given], or for two-factor authentication [for which it is
            required].)
            """
            saved_exception = None
            two_factor = otp is not None
            allowed_types = set()
            two_factor_types = {"keyboard-interactive", "password"}
            if passphrase is None and password is not None:
                passphrase = password
    
            # If GSS-API support and GSS-PI Key Exchange was performed, we attempt
            # authentication with gssapi-keyex.
            if gss_kex and self._transport.gss_kex_used:
                try:
                    self._transport.auth_gssapi_keyex(username)
                    return
                except Exception as e:
                    saved_exception = e
    
            # Try GSS-API authentication (gssapi-with-mic) only if GSS-API Key
            # Exchange is not performed, because if we use GSS-API for the key
            # exchange, there is already a fully established GSS-API context, so
            # why should we do that again?
            if gss_auth:
                try:
                    return self._transport.auth_gssapi_with_mic(
                        username, gss_host, gss_deleg_creds
                    )
                except Exception as e:
                    saved_exception = e
    
            if pkey is not None:
                try:
                    self._log(
                        DEBUG,
                        "Trying SSH key {}".format(
                            hexlify(pkey.get_fingerprint())
                        ),
                    )
                    allowed_types = set(
                        self._transport.auth_publickey(username, pkey)
                    )
                    two_factor = allowed_types & two_factor_types
                    if not two_factor:
                        return
                except SSHException as e:
                    saved_exception = e
    
            if not two_factor:
                for key_filename in key_filenames:
                    # TODO 4.0: leverage PKey.from_path() if we don't end up just
                    # killing SSHClient entirely
                    for pkey_class in (RSAKey, DSSKey, ECDSAKey, Ed25519Key):
                        try:
                            key = self._key_from_filepath(
                                key_filename, pkey_class, passphrase
                            )
                            allowed_types = set(
                                self._transport.auth_publickey(username, key)
                            )
                            two_factor = allowed_types & two_factor_types
                            if not two_factor:
                                return
                            break
                        except SSHException as e:
                            saved_exception = e
    
            if not two_factor and allow_agent:
                if self._agent is None:
                    self._agent = Agent()
    
                for key in self._agent.get_keys():
                    try:
                        id_ = hexlify(key.get_fingerprint())
                        self._log(DEBUG, "Trying SSH agent key {}".format(id_))
                        # for 2-factor auth a successfully auth'd key password
                        # will return an allowed 2fac auth method
                        allowed_types = set(
                            self._transport.auth_publickey(username, key)
                        )
                        two_factor = allowed_types & two_factor_types
                        if not two_factor:
                            return
                        break
                    except SSHException as e:
                        saved_exception = e
    
            if not two_factor:
                keyfiles = []
    
                for keytype, name in [
                    (RSAKey, "rsa"),
                    (DSSKey, "dsa"),
                    (ECDSAKey, "ecdsa"),
                    (Ed25519Key, "ed25519"),
                ]:
                    # ~/ssh/ is for windows
                    for directory in [".ssh", "ssh"]:
                        full_path = os.path.expanduser(
                            "~/{}/id_{}".format(directory, name)
                        )
                        if os.path.isfile(full_path):
                            # TODO: only do this append if below did not run
                            keyfiles.append((keytype, full_path))
                            if os.path.isfile(full_path + "-cert.pub"):
                                keyfiles.append((keytype, full_path + "-cert.pub"))
    
                if not look_for_keys:
                    keyfiles = []
    
                for pkey_class, filename in keyfiles:
                    try:
                        key = self._key_from_filepath(
                            filename, pkey_class, passphrase
                        )
                        # for 2-factor auth a successfully auth'd key will result
                        # in ['password']
                        allowed_types = set(
                            self._transport.auth_publickey(username, key)
                        )
                        two_factor = allowed_types & two_factor_types
                        if not two_factor:
                            return
                        break
                    except (SSHException, IOError) as e:
                        saved_exception = e
    
            if password is not None:
                if two_factor:
                    def handler(title, instructions, prompt_list):
                        """
                        duguex@duguex3060:~$ ssh qif@211.86.151.106
                        The authenticity of host '211.86.151.106 (211.86.151.106)' can't be established.
                        ED25519 key fingerprint is SHA256:Xlh6m/+F9yTXkQB0so9z/PAnz68dPqL5tL4JHMGzrz0.
                        This key is not known by any other names
                        Are you sure you want to continue connecting (yes/no/[fingerprint])? yes
                        Warning: Permanently added '211.86.151.106' (ED25519) to the list of known hosts.
                        (qif@211.86.151.106) Verification code:
                        (qif@211.86.151.106) Password:
                        """
                        answers = {'password': password, 'verification_code': otp}
                        response = []
                        for prompt in prompt_list:
                            prompt_str = prompt[0].lower().strip().replace(' ', '_').replace(':', '')
                            if prompt_str in answers:
                                response.append(answers[prompt_str])
                        return response
                    try:
                        self._transport.auth_interactive(username, handler)
                        return
                    except SSHException as e:
                        saved_exception = e
                else:
                    try:
                        self._transport.auth_password(username, password)
                        return
                    except SSHException as e:
                        saved_exception = e
            elif two_factor:
                try:
                    self._transport.auth_interactive_dumb(username)
                    return
                except SSHException as e:
                    saved_exception = e
    
            # if we got an auth-failed exception earlier, re-raise it
            if saved_exception is not None:
                raise saved_exception
            raise SSHException("No authentication methods available")